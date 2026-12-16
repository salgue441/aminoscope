"""Homolog-based leakage control between training data and evaluation proteins."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Protocol

import numpy as np

Runner = Callable[[list[str]], None]
Targets = Mapping[str, str] | Iterable[tuple[str, str]]


class HomologSearcher(Protocol):
    def search(
        self, queries: Mapping[str, str], targets: Targets, min_identity: float
    ) -> dict[str, float]:
        """Map each target with a hit at or above ``min_identity`` to its best identity."""


def parse_hits(text: str, min_identity: float) -> dict[str, float]:
    """Parse ``query<TAB>target<TAB>fident`` rows into target id -> best identity."""
    hits: dict[str, float] = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        identity = float(parts[2])
        if identity >= min_identity:
            hits[parts[1]] = max(identity, hits.get(parts[1], 0.0))
    return hits


def _run_subprocess(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def _pairs(sequences: Targets) -> Iterable[tuple[str, str]]:
    return sequences.items() if isinstance(sequences, Mapping) else sequences


def _write_fasta(path: Path, sequences: Targets) -> int:
    """Stream sequences to disk; returns how many were written."""
    count = 0
    with path.open("w") as handle:
        for name, seq in _pairs(sequences):
            handle.write(f">{name}\n{seq}\n")
            count += 1
    return count


class MMseqsSearcher:
    """Adapter that shells out to MMseqs2 ``easy-search``."""

    def __init__(
        self,
        workdir: Path,
        runner: Runner | None = None,
        threads: int = 8,
        memory_limit: str = "24G",
    ) -> None:
        self._workdir = Path(workdir)
        self._runner = runner or _run_subprocess
        self._threads = threads
        self._memory_limit = memory_limit

    def search(
        self, queries: Mapping[str, str], targets: Targets, min_identity: float
    ) -> dict[str, float]:
        if not queries:
            raise ValueError("queries must not be empty")
        self._workdir.mkdir(parents=True, exist_ok=True)
        query_path = self._workdir / "query.fasta"
        target_path = self._workdir / "target.fasta"
        out_path = self._workdir / "hits.tsv"
        _write_fasta(query_path, queries)
        if _write_fasta(target_path, targets) == 0:
            raise ValueError("targets must not be empty")
        cmd = [
            "mmseqs",
            "easy-search",
            str(query_path),
            str(target_path),
            str(out_path),
            str(self._workdir / "tmp"),
            "--min-seq-id",
            str(min_identity),
            # Defaults cap hits per query at 300 and favour speed; for leakage control we
            # need every relative, so lift the cap and raise sensitivity.
            "--max-seqs",
            "1000000",
            "-s",
            "6",
            "-e",
            "0.001",
            "--format-output",
            "query,target,fident",
            "--threads",
            str(self._threads),
            "--split-memory-limit",
            self._memory_limit,
        ]
        # cmd[4] is the output path: kept stable because tests and adapters rely on it.
        self._runner(cmd)
        return parse_hits(out_path.read_text(), min_identity)


def homolog_exclusion_ids(
    queries: Mapping[str, str],
    targets: Targets,
    searcher: HomologSearcher,
    identities: tuple[float, ...] = (0.3, 0.5),
) -> dict[float, set[str]]:
    """One search at the lowest threshold; stricter sets are subsets of its hits."""
    hits = searcher.search(queries, targets, min(identities))
    return {i: {t for t, ident in hits.items() if ident >= i} for i in identities}


def kept_indices(ids: list[str], excluded: set[str]) -> np.ndarray:
    return np.array([i for i, name in enumerate(ids) if name not in excluded], dtype=np.int64)
