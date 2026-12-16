"""On-disk token shards, readable by memory map, described by a hashed manifest."""

from __future__ import annotations

import hashlib
import json
from bisect import bisect_right
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class ShardInfo:
    tokens_file: str
    offsets_file: str
    n_sequences: int
    n_residues: int
    sha256: str


def _digest(*paths: Path, chunk_size: int = 1 << 24) -> str:
    h = hashlib.sha256()
    for path in paths:
        with path.open("rb") as handle:
            while chunk := handle.read(chunk_size):
                h.update(chunk)
    return h.hexdigest()


class ShardWriter:
    """Accumulates sequences and rolls over to a new shard when one is full."""

    def __init__(self, out_dir: Path, split: str, max_residues_per_shard: int) -> None:
        self._dir = Path(out_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._split = split
        self._limit = max_residues_per_shard
        self._buffer: list[np.ndarray] = []
        self._buffered_residues = 0
        self._shards: list[ShardInfo] = []

    def add(self, tokens: np.ndarray) -> None:
        if self._buffer and self._buffered_residues + len(tokens) > self._limit:
            self._flush()
        self._buffer.append(tokens.astype(np.uint8, copy=False))
        self._buffered_residues += len(tokens)

    def close(self) -> list[ShardInfo]:
        if self._buffer:
            self._flush()
        return list(self._shards)

    def _flush(self) -> None:
        index = len(self._shards)
        tokens_name = f"{self._split}-{index:05d}.tokens.npy"
        offsets_name = f"{self._split}-{index:05d}.offsets.npy"
        lengths = np.array([len(s) for s in self._buffer], dtype=np.int64)
        offsets = np.concatenate([[0], np.cumsum(lengths)]).astype(np.int64)
        np.save(self._dir / tokens_name, np.concatenate(self._buffer))
        np.save(self._dir / offsets_name, offsets)
        self._shards.append(
            ShardInfo(
                tokens_file=tokens_name,
                offsets_file=offsets_name,
                n_sequences=len(self._buffer),
                n_residues=int(offsets[-1]),
                sha256=_digest(self._dir / tokens_name, self._dir / offsets_name),
            )
        )
        self._buffer, self._buffered_residues = [], 0


class ShardReader:
    """Random access over all sequences of a split without loading them into RAM."""

    def __init__(self, directory: Path, shards: list[ShardInfo]) -> None:
        self._tokens = [np.load(Path(directory) / s.tokens_file, mmap_mode="r") for s in shards]
        self._offsets = [np.load(Path(directory) / s.offsets_file) for s in shards]
        self._starts: list[int] = []
        total = 0
        for s in shards:
            self._starts.append(total)
            total += s.n_sequences
        self._total = total

    def __len__(self) -> int:
        return self._total

    def __getitem__(self, index: int) -> np.ndarray:
        if index < 0:
            index += self._total
        if not 0 <= index < self._total:
            raise IndexError(index)
        shard = bisect_right(self._starts, index) - 1
        local = index - self._starts[shard]
        lo, hi = self._offsets[shard][local], self._offsets[shard][local + 1]
        return np.asarray(self._tokens[shard][lo:hi])


@dataclass
class Manifest:
    release: str
    filters: dict
    seed: int
    split: str
    shards: list[ShardInfo] = field(default_factory=list)

    @property
    def n_sequences(self) -> int:
        return sum(s.n_sequences for s in self.shards)

    @property
    def n_residues(self) -> int:
        return sum(s.n_residues for s in self.shards)

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2, sort_keys=True))

    @classmethod
    def load(cls, path: Path) -> Manifest:
        raw = json.loads(Path(path).read_text())
        raw["shards"] = [ShardInfo(**s) for s in raw["shards"]]
        return cls(**raw)

    def verify(self, directory: Path) -> None:
        directory = Path(directory)
        for shard in self.shards:
            actual = _digest(directory / shard.tokens_file, directory / shard.offsets_file)
            if actual != shard.sha256:
                raise ValueError(f"hash mismatch for {shard.tokens_file}")
