"""Learning-rate schedule: linear warm-up then cosine decay to a floor."""

from __future__ import annotations

import math


def warmup_cosine(
    step: int, warmup_steps: int, total_steps: int, peak_lr: float, min_ratio: float = 0.1
) -> float:
    if warmup_steps > total_steps:
        raise ValueError("warmup_steps must not exceed total_steps")
    if step < warmup_steps:
        return peak_lr * (step + 1) / warmup_steps
    decay_span = max(1, total_steps - warmup_steps)
    progress = min(1.0, (step - warmup_steps) / decay_span)
    floor = peak_lr * min_ratio
    return floor + (peak_lr - floor) * 0.5 * (1.0 + math.cos(math.pi * progress))
