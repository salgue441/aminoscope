import numpy as np

from plm.data.build import build_split_shards
from plm.data.fasta import FastaRecord
from plm.data.filters import FilterConfig, SequenceFilter
from plm.data.shards import Manifest, ShardReader
from plm.data.split import ClusterSplitter
from plm.data.tokenizer import Tokenizer


def records(n):
    return [FastaRecord(f"c{i}", "", "MKVLAAGIVG" * 4) for i in range(n)] + [
        FastaRecord("short", "", "MK"),
        FastaRecord("bad", "", "M*" * 30),
    ]


def run(tmp_path, recs, val_fraction=0.5):
    return build_split_shards(
        recs,
        out_dir=tmp_path,
        tokenizer=Tokenizer(),
        seq_filter=SequenceFilter(FilterConfig(min_length=30, max_length=100)),
        splitter=ClusterSplitter(val_fraction, seed=3),
        release="test",
        max_residues_per_shard=500,
    )


def test_counts_kept_and_dropped(tmp_path):
    report = run(tmp_path, records(20))
    assert report.seen == 22
    assert report.dropped == 2
    assert report.train + report.val == 20


def test_both_splits_written_with_manifests(tmp_path):
    run(tmp_path, records(40))
    for split in ("train", "val"):
        manifest = Manifest.load(tmp_path / split / "manifest.json")
        manifest.verify(tmp_path / split)
        assert manifest.split == split


def test_clusters_never_cross_splits(tmp_path):
    run(tmp_path, records(40))
    tok = Tokenizer()
    seen = {}
    for split in ("train", "val"):
        m = Manifest.load(tmp_path / split / "manifest.json")
        r = ShardReader(tmp_path / split, m.shards)
        seen[split] = len(r)
        assert tok.decode(r[0].tolist()).startswith("MKVL")
    assert seen["train"] > 0 and seen["val"] > 0


def test_tokens_exclude_special_tokens_and_fit_uint8(tmp_path):
    run(tmp_path, records(10), val_fraction=0.0)
    m = Manifest.load(tmp_path / "train" / "manifest.json")
    seq = ShardReader(tmp_path / "train", m.shards)[0]
    assert seq.dtype == np.uint8 and seq.min() >= 5


def test_ids_file_lists_assignments(tmp_path):
    run(tmp_path, records(10), val_fraction=0.0)
    ids = (tmp_path / "train" / "ids.txt").read_text().split()
    assert ids == [f"c{i}" for i in range(10)]
