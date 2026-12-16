"""Linear probes on frozen hidden states, always reported with two controls.

Controls: a random-init encoder (what the architecture gives for free) and shuffled
labels (what the probe can fit by chance). A probe score only means something relative
to both.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import torch
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split

from plm.data.tokenizer import Tokenizer
from plm.model.encoder import ProteinEncoder

MIN_PROBE_SAMPLES = 10
_HYDROPHOBIC = set("AVILMFWC")


def hydrophobic_fraction(sequence: str) -> float:
    return sum(c in _HYDROPHOBIC for c in sequence) / len(sequence)


def net_charge(sequence: str) -> int:
    return sum(c in "KR" for c in sequence) - sum(c in "DE" for c in sequence)


@torch.no_grad()
def extract_features(
    model: ProteinEncoder,
    tokenizer: Tokenizer,
    sequences: Sequence[str],
    layer: int,
    device: torch.device,
    batch_size: int = 32,
) -> np.ndarray:
    """Mean-pool one layer's hidden states over real residues (not specials or padding)."""
    model.to(device).eval()
    out = []
    for start in range(0, len(sequences), batch_size):
        encoded = [tokenizer.encode(s) for s in sequences[start : start + batch_size]]
        width = max(len(e) for e in encoded)
        ids = torch.full((len(encoded), width), tokenizer.pad_id, dtype=torch.long)
        pool = torch.zeros(len(encoded), width)
        for row, e in enumerate(encoded):
            ids[row, : len(e)] = torch.tensor(e)
            pool[row, 1 : len(e) - 1] = 1.0
        ids, pool = ids.to(device), pool.to(device)
        hidden = model(ids, (ids != tokenizer.pad_id).long(), return_hidden=True).hidden_states
        states = hidden[layer]
        pooled = (states * pool[..., None]).sum(1) / pool.sum(1, keepdim=True)
        out.append(pooled.cpu().numpy())
    return np.concatenate(out)


def fit_ridge_probe(features: np.ndarray, targets: np.ndarray, seed: int) -> float:
    """Held-out R^2 of a ridge regression from features to targets."""
    if len(features) < MIN_PROBE_SAMPLES:
        raise ValueError(f"a probe needs at least {MIN_PROBE_SAMPLES} samples, got {len(features)}")
    x_tr, x_te, y_tr, y_te = train_test_split(features, targets, test_size=0.3, random_state=seed)
    probe = Ridge(alpha=1.0).fit(x_tr, y_tr)
    return float(r2_score(y_te, probe.predict(x_te)))


def probe_with_controls(
    trained: ProteinEncoder,
    random_init: ProteinEncoder,
    tokenizer: Tokenizer,
    sequences: Sequence[str],
    target_fn: Callable[[str], float],
    layer: int,
    device: torch.device,
    seed: int,
) -> dict[str, float]:
    targets = np.array([target_fn(s) for s in sequences], dtype=float)
    real = extract_features(trained, tokenizer, sequences, layer, device)
    baseline = extract_features(random_init, tokenizer, sequences, layer, device)
    shuffled = np.random.default_rng(seed).permutation(targets)
    return {
        "model": fit_ridge_probe(real, targets, seed),
        "random_init": fit_ridge_probe(baseline, targets, seed),
        "shuffled_labels": fit_ridge_probe(real, shuffled, seed),
    }
