"""Minimal PDB reader: the C-alpha trace of one chain, which is all the viewer draws."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_THREE_TO_ONE = {
    "ALA": "A", "CYS": "C", "ASP": "D", "GLU": "E", "PHE": "F", "GLY": "G", "HIS": "H",
    "ILE": "I", "LYS": "K", "LEU": "L", "MET": "M", "ASN": "N", "PRO": "P", "GLN": "Q",
    "ARG": "R", "SER": "S", "THR": "T", "VAL": "V", "TRP": "W", "TYR": "Y", "MSE": "M",
}  # fmt: skip


@dataclass(frozen=True)
class Structure:
    sequence: str
    coords: np.ndarray  # (n, 3) C-alpha positions in angstroms
    residue_numbers: list[int]

    def normalized(self) -> Structure:
        """Centre on the centroid and scale so the farthest residue sits at radius 1."""
        centred = self.coords - self.coords.mean(axis=0)
        radius = np.linalg.norm(centred, axis=1).max()
        return Structure(self.sequence, centred / (radius or 1.0), self.residue_numbers)


def parse_ca_trace(pdb_text: str, chain: str | None = None) -> Structure:
    letters: list[str] = []
    coords: list[list[float]] = []
    numbers: list[int] = []
    seen: set[tuple[int, str]] = set()
    chosen = chain
    for line in pdb_text.splitlines():
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM") or line[12:16].strip() != "CA":
            continue
        if line[16] not in " A":
            continue
        residue = _THREE_TO_ONE.get(line[17:20])
        line_chain = line[21]
        chosen = chosen or line_chain
        key = (int(line[22:26]), line[26])
        if line_chain != chosen or residue is None or key in seen:
            continue
        seen.add(key)
        letters.append(residue)
        numbers.append(key[0])
        coords.append([float(line[30:38]), float(line[38:46]), float(line[46:54])])
    if not letters:
        raise ValueError("no C-alpha atoms found")
    return Structure("".join(letters), np.array(coords), numbers)
