import json

import numpy as np
import pytest

from plm.data.shards import Manifest, ShardReader, ShardWriter


def write(tmp_path, seqs, shard_residues=10, split="train"):
    w = ShardWriter(tmp_path, split=split, max_residues_per_shard=shard_residues)
    for s in seqs:
        w.add(np.array(s, dtype=np.uint8))
    return w.close()


def test_roundtrip_single_shard(tmp_path):
    seqs = [[5, 6, 7], [8, 9]]
    shards = write(tmp_path, seqs, shard_residues=100)
    reader = ShardReader(tmp_path, shards)
    assert len(reader) == 2
    assert reader[0].tolist() == [5, 6, 7]
    assert reader[1].tolist() == [8, 9]


def test_rolls_over_to_new_shard_when_full(tmp_path):
    shards = write(tmp_path, [[5] * 6, [6] * 6, [7] * 3], shard_residues=10)
    assert [s.n_residues for s in shards] == [6, 9]
    reader = ShardReader(tmp_path, shards)
    assert [len(reader[i]) for i in range(3)] == [6, 6, 3]


def test_negative_and_out_of_range_index(tmp_path):
    reader = ShardReader(tmp_path, write(tmp_path, [[5, 6]], 100))
    assert reader[-1].tolist() == [5, 6]
    with pytest.raises(IndexError):
        reader[1]


def test_empty_writer_creates_no_shards(tmp_path):
    assert write(tmp_path, []) == []
    assert len(ShardReader(tmp_path, [])) == 0


def test_shard_info_counts_and_hash_are_stable(tmp_path):
    (tmp_path / "a").mkdir()
    a = write(tmp_path / "a", [[5, 6, 7]], 100)
    b = write(tmp_path, [[5, 6, 7]], 100)
    assert a[0].sha256 == b[0].sha256
    assert (b[0].n_sequences, b[0].n_residues) == (1, 3)


def test_manifest_json_roundtrip_and_verify(tmp_path):
    shards = write(tmp_path, [[5, 6, 7]], 100)
    manifest = Manifest(
        release="r1", filters={"min_length": 3}, seed=7, split="train", shards=shards
    )
    path = tmp_path / "manifest.json"
    manifest.save(path)
    loaded = Manifest.load(path)
    assert loaded == manifest
    assert loaded.n_sequences == 1
    loaded.verify(tmp_path)


def test_verify_detects_corruption(tmp_path):
    shards = write(tmp_path, [[5, 6, 7]], 100)
    manifest = Manifest("r1", {}, 0, "train", shards)
    target = tmp_path / shards[0].tokens_file
    target.write_bytes(b"\x09\x09\x09")
    with pytest.raises(ValueError, match="hash mismatch"):
        manifest.verify(tmp_path)


def test_manifest_file_is_plain_json(tmp_path):
    shards = write(tmp_path, [[5]], 100)
    path = tmp_path / "m.json"
    Manifest("r", {}, 1, "val", shards).save(path)
    assert json.loads(path.read_text())["release"] == "r"


def test_digest_is_chunk_size_independent(tmp_path):
    from plm.data import shards

    path = tmp_path / "blob"
    path.write_bytes(bytes(range(256)) * 100)
    full = shards._digest(path)
    assert shards._digest(path, chunk_size=7) == full
