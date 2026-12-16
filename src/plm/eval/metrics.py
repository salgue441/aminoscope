"""Evaluation metrics."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.stats import spearmanr


def spearman(predicted: Sequence[float], observed: Sequence[float]) -> float:
    """Spearman rank correlation; NaN when either input is constant."""
    p, o = np.asarray(predicted, dtype=float), np.asarray(observed, dtype=float)
    if np.ptp(p) == 0 or np.ptp(o) == 0:
        return float("nan")
    return float(spearmanr(p, o).statistic)


def mean_spearman(values: Sequence[float]) -> float:
    finite = [v for v in values if not np.isnan(v)]
    return float(np.mean(finite)) if finite else float("nan")
