"""Stream FASTA records through filter, split and tokenizer into shards."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from plm.data.fasta import FastaRecord
from plm.data.filters import SequenceFilter
from plm.data.shards import Manifest, ShardWriter
from plm.data.split import ClusterSplitter
from plm.data.tokenizer import Tokenizer


@dataclass(frozen=True)
class BuildReport:
    seen: int
    dropped: int
    train: int
    val: int


def build_split_shards(
    records: Iterable[FastaRecord],
    out_dir: Path,
    tokenizer: Tokenizer,
    seq_filter: SequenceFilter,
    splitter: ClusterSplitter,
    release: str,
    max_residues_per_shard: int = 50_000_000,
) -> BuildReport:
    out_dir = Path(out_dir)
    writers = {
        split: ShardWriter(out_dir / split, split, max_residues_per_shard)
        for split in ("train", "val")
    }
    ids: dict[str, list[str]] = {"train": [], "val": []}
    seen = dropped = 0
    for record in records:
        seen += 1
        if not seq_filter.accepts(record.sequence):
            dropped += 1
            continue
        split = splitter.assign(record.id)
        tokens = tokenizer.encode(record.sequence, add_special=False)
        writers[split].add(np.array(tokens, dtype=np.uint8))
        ids[split].append(record.id)
    for split, writer in writers.items():
        manifest = Manifest(
            release=release,
            filters=asdict(seq_filter.config),
            seed=splitter.seed,
            split=split,
            shards=writer.close(),
        )
        manifest.save(out_dir / split / "manifest.json")
        (out_dir / split / "ids.txt").write_text("".join(f"{i}\n" for i in ids[split]))
    return BuildReport(seen, dropped, len(ids["train"]), len(ids["val"]))
