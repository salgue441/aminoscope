"""Per-residue mutation sensitivity from a checkpoint, for the viewer and the API."""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

import numpy as np
import torch

from plm.data.tokenizer import STANDARD_AMINO_ACIDS, Tokenizer
from plm.eval.scoring import MaskedMarginalScorer
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.train.checkpoint import CheckpointStore


def residue_sensitivity(matrix: np.ndarray, sequence: str) -> np.ndarray:
    """Mean predicted loss (-log-ratio) over the 19 substitutions at each position.

    High = the model expects this residue to be constrained. The wild-type column is
    excluded, since its log-ratio is exactly zero by construction.
    """
    wt_columns = np.array([STANDARD_AMINO_ACIDS.index(a) for a in sequence])
    mask = np.ones_like(matrix, dtype=bool)
    mask[np.arange(len(sequence)), wt_columns] = False
    return -(matrix * mask).sum(axis=1) / 19.0


def rank_normalize(values: np.ndarray) -> np.ndarray:
    """Map values to [0, 1] by rank, so colours are comparable across checkpoints."""
    if len(values) == 0:
        return values
    if np.ptp(values) == 0:
        return np.full(len(values), 0.5)
    ranks = values.argsort().argsort()
    return ranks / (len(values) - 1)


class ProfileService:
    """Loads checkpoints lazily on CPU and answers profile queries."""

    def __init__(
        self, run_dir: Path, model_config: ModelConfig, device: torch.device, cache_size: int = 3
    ) -> None:
        self._run_dir = Path(run_dir)
        self._cfg = model_config
        self._device = device
        self._store = CheckpointStore(self._run_dir / "checkpoints")
        self._cache_size = cache_size
        self._scorers: OrderedDict[int, MaskedMarginalScorer] = OrderedDict()
        self._tok = Tokenizer()

    @property
    def max_residues(self) -> int:
        return self._cfg.max_len - 2

    def checkpoints(self) -> list[dict]:
        metrics = self._validation_metrics()
        return [
            {
                "step": step,
                "val_loss": metrics.get(step, {}).get("val/loss"),
                "val_perplexity": metrics.get(step, {}).get("val/perplexity"),
            }
            for step in self._store.steps()
        ]

    def _validation_metrics(self) -> dict[int, dict]:
        path = self._run_dir / "metrics.jsonl"
        if not path.exists():
            return {}
        found: dict[int, dict] = {}
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if "val/loss" in row:
                found[row["step"]] = row
        return found

    def _scorer(self, step: int) -> MaskedMarginalScorer:
        if step in self._scorers:
            self._scorers.move_to_end(step)
            return self._scorers[step]
        if step not in self._store.steps():
            raise KeyError(f"no checkpoint at step {step}")
        model = ProteinEncoder(self._cfg)
        model.load_state_dict(self._store.load(step)["model"])
        scorer = MaskedMarginalScorer(model, self._tok, self._device)
        self._scorers[step] = scorer
        while len(self._scorers) > self._cache_size:
            self._scorers.popitem(last=False)
        return scorer

    def profile(self, sequence: str, step: int) -> dict[str, list[float]]:
        if len(sequence) > self.max_residues:
            raise ValueError(f"sequence too long: {len(sequence)} > {self.max_residues}")
        scorer = self._scorer(step)
        sensitivity = residue_sensitivity(scorer.mutation_matrix(sequence), sequence)
        return {
            "sensitivity": sensitivity.tolist(),
            "normalized": rank_normalize(sensitivity).tolist(),
        }
