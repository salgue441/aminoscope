"""Masked-language-model dataset, collation and a resumable epoch sampler."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import torch

from plm.data.tokenizer import Tokenizer

IGNORE_INDEX = -100


class SequenceStore(Protocol):
    def __len__(self) -> int: ...
    def __getitem__(self, index: int) -> np.ndarray: ...


def apply_mlm_masking(
    ids: np.ndarray, tokenizer: Tokenizer, mask_prob: float, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """BERT-style masking: 80% <mask>, 10% random residue, 10% unchanged.

    ``ids`` includes <cls>/<eos>, which are never selected. At least one position is
    always selected so every sequence contributes to the loss.
    """
    inputs = ids.copy()
    labels = np.full_like(ids, IGNORE_INDEX)
    candidates = np.flatnonzero((ids != tokenizer.cls_id) & (ids != tokenizer.eos_id))
    n_select = min(len(candidates), max(1, int(round(len(candidates) * mask_prob))))
    chosen = rng.choice(candidates, size=n_select, replace=False)
    labels[chosen] = ids[chosen]
    roll = rng.random(n_select)
    inputs[chosen[roll < 0.8]] = tokenizer.mask_id
    randomised = chosen[(roll >= 0.8) & (roll < 0.9)]
    inputs[randomised] = rng.choice(tokenizer.standard_amino_ids, size=len(randomised))
    return inputs, labels


class MaskedLMDataset:
    """Deterministic per (seed, epoch, index): the same item is rebuilt after a resume."""

    def __init__(
        self,
        store: SequenceStore,
        tokenizer: Tokenizer,
        max_len: int,
        mask_prob: float,
        seed: int,
        indices: np.ndarray | None = None,
    ) -> None:
        self._store = store
        self._tok = tokenizer
        self._max_len = max_len
        self._mask_prob = mask_prob
        self._seed = seed
        self._indices = indices
        self._epoch = 0

    def set_epoch(self, epoch: int) -> None:
        self._epoch = epoch

    def __len__(self) -> int:
        return len(self._indices) if self._indices is not None else len(self._store)

    def __getitem__(self, index: int) -> dict[str, np.ndarray]:
        real = int(self._indices[index]) if self._indices is not None else index
        rng = np.random.default_rng([self._seed, self._epoch, real])
        residues = np.asarray(self._store[real])
        window = self._max_len - 2
        if len(residues) > window:
            start = int(rng.integers(0, len(residues) - window + 1))
            residues = residues[start : start + window]
        ids = np.concatenate([[self._tok.cls_id], residues, [self._tok.eos_id]]).astype(np.int64)
        inputs, labels = apply_mlm_masking(ids, self._tok, self._mask_prob, rng)
        return {"input_ids": inputs, "labels": labels}


@dataclass
class Batch:
    input_ids: torch.Tensor
    attention_mask: torch.Tensor
    labels: torch.Tensor

    def to(self, device: torch.device | str) -> Batch:
        return Batch(
            self.input_ids.to(device), self.attention_mask.to(device), self.labels.to(device)
        )


def collate(items: list[dict[str, np.ndarray]], pad_id: int) -> Batch:
    width = max(len(item["input_ids"]) for item in items)
    input_ids = torch.full((len(items), width), pad_id, dtype=torch.long)
    labels = torch.full((len(items), width), IGNORE_INDEX, dtype=torch.long)
    mask = torch.zeros((len(items), width), dtype=torch.long)
    for row, item in enumerate(items):
        n = len(item["input_ids"])
        input_ids[row, :n] = torch.as_tensor(item["input_ids"], dtype=torch.long)
        labels[row, :n] = torch.as_tensor(item["labels"], dtype=torch.long)
        mask[row, :n] = 1
    return Batch(input_ids, mask, labels)


class ResumableSampler:
    """Epoch permutations that depend only on (seed, epoch), so resuming is exact."""

    def __init__(self, size: int, seed: int) -> None:
        self._size = size
        self._seed = seed

    def order(self, epoch: int) -> np.ndarray:
        return np.random.default_rng([self._seed, epoch]).permutation(self._size)

    def iter_from(self, epoch: int, position: int) -> Iterator[int]:
        if not 0 <= position <= self._size:
            raise ValueError(f"position {position} outside [0, {self._size}]")
        yield from (int(i) for i in self.order(epoch)[position:])
