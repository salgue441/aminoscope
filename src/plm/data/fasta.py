"""Streaming FASTA reader (plain or gzip) that never loads a whole file."""

from __future__ import annotations

import gzip
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import islice
from pathlib import Path


@dataclass(frozen=True)
class FastaRecord:
    id: str
    description: str
    sequence: str


def parse_fasta_lines(lines: Iterable[str]) -> Iterator[FastaRecord]:
    header: str | None = None
    chunks: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header is not None:
                yield _make_record(header, chunks)
            header, chunks = line[1:], []
        elif header is None:
            raise ValueError("sequence data before first header")
        else:
            chunks.append(line)
    if header is not None:
        yield _make_record(header, chunks)


def _make_record(header: str, chunks: list[str]) -> FastaRecord:
    ident, _, description = header.partition(" ")
    return FastaRecord(ident, description, "".join(chunks))


def iter_fasta(path: str | Path, limit: int | None = None) -> Iterator[FastaRecord]:
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as handle:
        records = parse_fasta_lines(handle)
        yield from islice(records, limit) if limit is not None else records
