"""Run a scorer over assays and render a comparison table."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from plm.eval.metrics import mean_spearman, spearman
from plm.eval.proteingym import Assay
from plm.eval.scoring import MutationScorer


@dataclass(frozen=True)
class AssayResult:
    assay_id: str
    n_variants: int
    spearman: float


def evaluate_assays(
    assays: Sequence[Assay], scorer: MutationScorer, singles_only: bool = False
) -> list[AssayResult]:
    results = []
    for assay in assays:
        rows = [r for r in assay.rows if not singles_only or len(r.mutations) == 1]
        predicted = scorer.score(assay.wild_type, [r.mutations for r in rows])
        observed = [r.score for r in rows]
        results.append(AssayResult(assay.id, len(rows), spearman(predicted, observed)))
    return results


def to_markdown(results: Mapping[str, Sequence[AssayResult]]) -> str:
    lines = ["| Model | Assays | Mean Spearman |", "|---|---:|---:|"]
    for name, rows in results.items():
        mean = mean_spearman([r.spearman for r in rows])
        shown = "n/a" if np.isnan(mean) else f"{mean:.3f}"
        lines.append(f"| {name} | {len(rows)} | {shown} |")
    return "\n".join(lines)
