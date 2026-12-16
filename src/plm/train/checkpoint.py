"""Atomic checkpoint storage with rolling retention plus permanent milestones."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import numpy as np
import torch

_PATTERN = re.compile(r"step-(\d+)\.pt$")


def log_spaced_steps(total_steps: int, count: int) -> list[int]:
    """Roughly geometric milestones in [1, total_steps], always ending at total_steps."""
    raw = np.geomspace(1, total_steps, count)
    return sorted({int(round(x)) for x in raw} | {total_steps})


class CheckpointStore:
    def __init__(
        self, directory: Path, keep_last: int = 3, permanent_steps: set[int] | None = None
    ) -> None:
        if keep_last < 1:
            raise ValueError("keep_last must be at least 1")
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._keep_last = keep_last
        self._permanent = set(permanent_steps or ())

    @property
    def permanent_steps(self) -> set[int]:
        return set(self._permanent)

    def _path(self, step: int) -> Path:
        return self._dir / f"step-{step:08d}.pt"

    def steps(self) -> list[int]:
        found = (_PATTERN.search(p.name) for p in self._dir.iterdir())
        return sorted(int(m.group(1)) for m in found if m)

    def save(self, state: dict[str, Any], step: int) -> None:
        final = self._path(step)
        tmp = final.with_suffix(".pt.tmp")
        with tmp.open("wb") as handle:
            torch.save(state, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, final)
        self._fsync_directory()
        self._prune()

    def _fsync_directory(self) -> None:
        fd = os.open(self._dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _prune(self) -> None:
        rolling = [s for s in self.steps() if s not in self._permanent]
        for step in rolling[: -self._keep_last]:
            self._path(step).unlink()

    def load(self, step: int) -> dict[str, Any]:
        path = self._path(step)
        if not path.exists():
            raise FileNotFoundError(path)
        return torch.load(path, weights_only=True)

    def load_latest(self) -> dict[str, Any] | None:
        steps = self.steps()
        for step in reversed(steps):
            try:
                return self.load(step)
            except Exception:  # truncated or corrupt file: fall back to the previous one
                continue
        if steps:
            raise RuntimeError(f"no readable checkpoint in {self._dir}")
        return None
