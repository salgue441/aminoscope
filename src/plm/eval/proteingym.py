"""ProteinGym substitution assays: parsing and loading."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

import pandas as pd

_MUTATION = re.compile(r"^([A-Z])(\d+)([A-Z])$")
_ZIP_PREFIX = "DMS_ProteinGym_substitutions"


@dataclass(frozen=True)
class Mutation:
    wild_type: str
    position: int  # 1-based, in the target sequence
    mutant: str


def parse_mutations(text: str) -> tuple[Mutation, ...]:
    mutations = []
    for part in text.split(":"):
        match = _MUTATION.match(part)
        if match is None:
            raise ValueError(f"malformed mutation {part!r} in {text!r}")
        mutations.append(Mutation(match[1], int(match[2]), match[3]))
    return tuple(mutations)


@dataclass(frozen=True)
class AssayRow:
    mutations: tuple[Mutation, ...]
    score: float


@dataclass(frozen=True)
class Assay:
    id: str
    wild_type: str
    rows: list[AssayRow]

    @property
    def n_single(self) -> int:
        return sum(len(r.mutations) == 1 for r in self.rows)


def read_assay(assay_id: str, handle: TextIO, target_sequence: str) -> Assay:
    frame = pd.read_csv(handle, usecols=["mutant", "DMS_score"])
    rows = []
    for mutant, score in zip(frame["mutant"], frame["DMS_score"], strict=True):
        mutations = parse_mutations(mutant)
        for m in mutations:
            if target_sequence[m.position - 1 : m.position] != m.wild_type:
                raise ValueError(f"wild-type mismatch for {m} in assay {assay_id}")
        rows.append(AssayRow(mutations, float(score)))
    return Assay(assay_id, target_sequence, rows)


def load_assay_from_zip(zip_path: Path, assay_id: str, target_sequence: str) -> Assay:
    member = f"{_ZIP_PREFIX}/{assay_id}.csv"
    with zipfile.ZipFile(zip_path) as archive:
        if member not in archive.namelist():
            raise KeyError(f"assay {assay_id} not found in {zip_path}")
        with archive.open(member) as raw:
            return read_assay(assay_id, io.TextIOWrapper(raw), target_sequence)


@dataclass(frozen=True)
class ReferenceEntry:
    target_seq: str
    has_multiple: bool


def load_reference(path: Path) -> dict[str, ReferenceEntry]:
    frame = pd.read_csv(path, usecols=["DMS_id", "target_seq", "includes_multiple_mutants"])
    return {
        row.DMS_id: ReferenceEntry(row.target_seq, _as_flag(row.includes_multiple_mutants))
        for row in frame.itertuples()
    }


def _as_flag(value: object) -> bool:
    """Parse a possibly-missing boolean cell; ``bool("False")`` would be True."""
    return str(value).strip().lower() in {"true", "1", "yes"}
