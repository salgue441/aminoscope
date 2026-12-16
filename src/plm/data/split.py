"""Deterministic cluster-level train/validation assignment.

UniRef50 entries are cluster representatives, so assigning by cluster id keeps
members of one cluster on the same side of the split.
"""

from __future__ import annotations

import hashlib
from typing import Literal

Split = Literal["train", "val"]


class ClusterSplitter:
    def __init__(self, val_fraction: float, seed: int) -> None:
        if not 0.0 <= val_fraction <= 1.0:
            raise ValueError("val_fraction must be within [0, 1]")
        self._val_fraction = val_fraction
        self._seed = seed

    @property
    def seed(self) -> int:
        return self._seed

    def assign(self, cluster_id: str) -> Split:
        digest = hashlib.sha256(f"{self._seed}:{cluster_id}".encode()).digest()
        score = int.from_bytes(digest[:8], "big") / 2**64
        return "val" if score < self._val_fraction else "train"
