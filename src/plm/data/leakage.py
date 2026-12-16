"""Homolog-based leakage control between training data and evaluation proteins."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

import numpy as np

Runner = Callable[[list[str]], None]


class HomologSearcher(Protocol):
    def search(
        self, queries: Mapping[str, str], targets: Mapping[str, str], min_identity: float
    ) -> set[str]:
        """Return ids of targets with a hit to any query at or above ``min_identity``."""


def parse_hits(text: str, min_identity: float) -> set[str]:
    """Parse ``query<TAB>target<TAB>fident`` rows into the set of qualifying target ids."""
    hits: set[str] = set()
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        if float(parts[2]) >= min_identity:
            hits.add(parts[1])
    return hits


def _run_subprocess(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def _write_fasta(path: Path, sequences: Mapping[str, str]) -> None:
    path.write_text("".join(f">{name}\n{seq}\n" for name, seq in sequences.items()))


class MMseqsSearcher:
    """Adapter that shells out to MMseqs2 ``easy-search``."""

    def __init__(self, workdir: Path, runner: Runner | None = None, threads: int = 8) -> None:
        self._workdir = Path(workdir)
        self._runner = runner or _run_subprocess
        self._threads = threads

    def search(
        self, queries: Mapping[str, str], targets: Mapping[str, str], min_identity: float
    ) -> set[str]:
        if not queries or not targets:
            raise ValueError("queries and targets must not be empty")
        self._workdir.mkdir(parents=True, exist_ok=True)
        query_path = self._workdir / "query.fasta"
        target_path = self._workdir / "target.fasta"
        out_path = self._workdir / "hits.tsv"
        _write_fasta(query_path, queries)
        _write_fasta(target_path, targets)
        cmd = [
            "mmseqs",
            "easy-search",
            str(query_path),
            str(target_path),
            str(out_path),
            str(self._workdir / "tmp"),
            "--min-seq-id",
            str(min_identity),
            "--format-output",
            "query,target,fident",
            "--threads",
            str(self._threads),
        ]
        # cmd[4] is the output path: kept stable because tests and adapters rely on it.
        self._runner(cmd)
        return parse_hits(out_path.read_text(), min_identity)


def homolog_exclusion_ids(
    queries: Mapping[str, str],
    targets: Mapping[str, str],
    searcher: HomologSearcher,
    identities: tuple[float, ...] = (0.3, 0.5),
) -> dict[float, set[str]]:
    return {i: searcher.search(queries, targets, i) for i in identities}


def kept_indices(ids: list[str], excluded: set[str]) -> np.ndarray:
    return np.array([i for i, name in enumerate(ids) if name not in excluded], dtype=np.int64)
