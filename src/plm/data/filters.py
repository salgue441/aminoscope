"""Sequence quality filters applied before sharding."""

from __future__ import annotations

from dataclasses import dataclass

from plm.data.tokenizer import EXTENDED_AMINO_ACIDS, STANDARD_AMINO_ACIDS

_VALID = set(STANDARD_AMINO_ACIDS + EXTENDED_AMINO_ACIDS)
_AMBIGUOUS = set("BXZUO")


@dataclass(frozen=True)
class FilterConfig:
    min_length: int = 30
    max_length: int = 1022
    max_ambiguous_fraction: float = 0.05

    def __post_init__(self) -> None:
        if self.min_length > self.max_length:
            raise ValueError("min_length must not exceed max_length")
        if not 0.0 <= self.max_ambiguous_fraction <= 1.0:
            raise ValueError("max_ambiguous_fraction must be within [0, 1]")


class SequenceFilter:
    def __init__(self, config: FilterConfig) -> None:
        self._config = config

    @property
    def config(self) -> FilterConfig:
        return self._config

    def accepts(self, sequence: str) -> bool:
        cfg = self._config
        seq = sequence.upper()
        if not seq or not cfg.min_length <= len(seq) <= cfg.max_length:
            return False
        if not set(seq) <= _VALID:
            return False
        ambiguous = sum(c in _AMBIGUOUS for c in seq)
        return ambiguous / len(seq) <= cfg.max_ambiguous_fraction
