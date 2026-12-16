"""Typed configuration loaded from YAML; unknown keys fail loudly."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import yaml

from plm.model.config import PRESETS, ModelConfig
from plm.train.trainer import TrainConfig

T = TypeVar("T")


def load_yaml(path: str | Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping at top level")
    return data


def _build(cls: type[T], values: dict[str, Any]) -> T:
    names = {f.name for f in dataclasses.fields(cls)}
    unknown = set(values) - names
    if unknown:
        raise ValueError(f"unknown keys for {cls.__name__}: {sorted(unknown)}")
    return cls(**values)


@dataclass(frozen=True)
class DataConfig:
    release: str = "UniRef50_2026_04"
    min_length: int = 30
    max_length: int = 1022
    max_ambiguous_fraction: float = 0.05
    val_fraction: float = 0.005
    seed: int = 0
    shard_residues: int = 50_000_000

    @classmethod
    def from_dict(cls, values: dict[str, Any]) -> DataConfig:
        return _build(cls, values)


@dataclass(frozen=True)
class EvalConfig:
    singles_only: bool = True
    max_assays: int = 0
    batch_size: int = 16

    @classmethod
    def from_dict(cls, values: dict[str, Any]) -> EvalConfig:
        return _build(cls, values)


@dataclass(frozen=True)
class RunConfig:
    """Trainer settings plus the run-level knobs that surround the trainer."""

    trainer: TrainConfig
    mask_prob: float = 0.15
    milestones: int = 8
    keep_last: int = 3


def train_config(values: dict[str, Any]) -> RunConfig:
    values = dict(values)
    extras = {k: values.pop(k) for k in ("mask_prob", "milestones", "keep_last") if k in values}
    return RunConfig(trainer=_build(TrainConfig, values), **extras)


def model_config(values: dict[str, Any], vocab_size: int) -> ModelConfig:
    values = dict(values)
    preset = values.pop("preset", None)
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; expected one of {sorted(PRESETS)}")
    unknown = set(values) - {"max_len", "dropout"}
    if unknown:
        raise ValueError(f"unknown keys for model config: {sorted(unknown)}")
    return dataclasses.replace(PRESETS[preset], vocab_size=vocab_size, **values)
