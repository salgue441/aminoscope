"""Zero-shot mutation-effect scorers behind a single small interface."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import numpy as np
import torch
from Bio.Align import substitution_matrices

from plm.data.tokenizer import STANDARD_AMINO_ACIDS, Tokenizer
from plm.eval.proteingym import Mutation
from plm.model.encoder import ProteinEncoder


class MutationScorer(Protocol):
    def score(self, wild_type: str, variants: Sequence[tuple[Mutation, ...]]) -> np.ndarray:
        """Higher score = predicted to be better tolerated."""


def _check_wild_type(wild_type: str, variants: Sequence[tuple[Mutation, ...]]) -> None:
    for variant in variants:
        for m in variant:
            if wild_type[m.position - 1 : m.position] != m.wild_type:
                raise ValueError(f"wild-type mismatch at {m}")


class MaskedMarginalScorer:
    """log p(mutant) - log p(wild-type) with the mutated position masked.

    Multiple mutations are scored as the sum of their independent single-site terms.
    """

    def __init__(
        self,
        model: ProteinEncoder,
        tokenizer: Tokenizer,
        device: torch.device,
        batch_size: int = 16,
    ) -> None:
        self.model = model.to(device).eval()
        self._tok, self._device, self._batch = tokenizer, device, batch_size

    def score(self, wild_type: str, variants: Sequence[tuple[Mutation, ...]]) -> np.ndarray:
        _check_wild_type(wild_type, variants)
        positions = sorted({m.position for v in variants for m in v})
        log_probs = self._site_log_probs(wild_type, positions)
        scores = np.zeros(len(variants))
        for i, variant in enumerate(variants):
            for m in variant:
                row = log_probs[m.position]
                scores[i] += (
                    row[self._tok.token_to_id(m.mutant)] - row[self._tok.token_to_id(m.wild_type)]
                )
        return scores

    def mutation_matrix(self, wild_type: str) -> np.ndarray:
        """Effect of every substitution: ``log p(aa) - log p(wt)`` per position, shape (L, 20)."""
        if not set(wild_type) <= set(STANDARD_AMINO_ACIDS):
            raise ValueError("mutation_matrix needs standard amino acids only")
        log_probs = self._site_log_probs(wild_type, list(range(1, len(wild_type) + 1)))
        columns = [self._tok.token_to_id(a) for a in STANDARD_AMINO_ACIDS]
        matrix = np.zeros((len(wild_type), 20))
        for i, wt_aa in enumerate(wild_type):
            row = log_probs[i + 1]
            matrix[i] = row[columns] - row[self._tok.token_to_id(wt_aa)]
        return matrix

    def _site_log_probs(self, wild_type: str, positions: list[int]) -> dict[int, np.ndarray]:
        window = self.model.cfg.max_len - 2
        result: dict[int, np.ndarray] = {}
        for start in range(0, len(positions), self._batch):
            chunk = positions[start : start + self._batch]
            rows, mask_index = [], []
            for pos in chunk:
                lo = min(max(pos - 1 - window // 2, 0), max(len(wild_type) - window, 0))
                ids = self._tok.encode(wild_type[lo : lo + window])
                index = pos - 1 - lo + 1
                ids[index] = self._tok.mask_id
                rows.append(ids)
                mask_index.append(index)
            width = max(len(r) for r in rows)
            batch = torch.full((len(rows), width), self._tok.pad_id, dtype=torch.long)
            attn = torch.zeros_like(batch)
            for r, ids in enumerate(rows):
                batch[r, : len(ids)] = torch.tensor(ids)
                attn[r, : len(ids)] = 1
            with torch.no_grad():
                logits = self.model(batch.to(self._device), attn.to(self._device)).logits
            for r, pos in enumerate(chunk):
                result[pos] = logits[r, mask_index[r]].float().log_softmax(-1).cpu().numpy()
        return result


class Blosum62Scorer:
    """Substitution-matrix baseline: no learning, no context."""

    def __init__(self) -> None:
        self._matrix = substitution_matrices.load("BLOSUM62")

    def score(self, wild_type: str, variants: Sequence[tuple[Mutation, ...]]) -> np.ndarray:
        _check_wild_type(wild_type, variants)
        return np.array(
            [sum(self._matrix[m.wild_type][m.mutant] for m in v) for v in variants], dtype=float
        )
