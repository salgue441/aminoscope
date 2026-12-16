import numpy as np
import pytest
import torch

from plm.data.tokenizer import Tokenizer
from plm.eval.probes import (
    extract_features,
    fit_ridge_probe,
    hydrophobic_fraction,
    net_charge,
    probe_with_controls,
)
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder

TOK = Tokenizer()
CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=2, n_heads=4, d_ff=64, max_len=64)
AA = "ACDEFGHIKLMNPQRSTVWY"


def seqs(n=120, length=30, seed=0):
    rng = np.random.default_rng(seed)
    return ["".join(rng.choice(list(AA), size=length)) for _ in range(n)]


def test_targets_are_computed_from_sequence():
    assert hydrophobic_fraction("AAGG") == pytest.approx(0.5)
    assert net_charge("KKDE") == 0
    assert net_charge("KKR") == 3


def test_extract_features_shape_and_layer_choice():
    model = ProteinEncoder(CFG)
    sample = seqs(5)
    last = extract_features(model, TOK, sample, layer=-1, device=torch.device("cpu"), batch_size=2)
    first = extract_features(model, TOK, sample, layer=0, device=torch.device("cpu"), batch_size=2)
    assert last.shape == (5, 32) and first.shape == (5, 32)
    assert not np.allclose(last, first)


def test_extract_features_mean_pools_only_real_residues():
    model = ProteinEncoder(CFG)
    a = extract_features(model, TOK, ["MKVLA"], -1, torch.device("cpu"), batch_size=1)
    b = extract_features(model, TOK, ["MKVLA", "MKVLAAGIVGLLKVLAAGIV"], -1,
                         torch.device("cpu"), batch_size=2)  # fmt: skip
    np.testing.assert_allclose(a[0], b[0], atol=1e-5)


def test_ridge_probe_recovers_linear_signal():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, 8))
    y = x @ rng.normal(size=8)
    assert fit_ridge_probe(x, y, seed=0) > 0.95


def test_ridge_probe_on_noise_is_near_zero_or_negative():
    rng = np.random.default_rng(0)
    assert fit_ridge_probe(rng.normal(size=(200, 8)), rng.normal(size=200), seed=0) < 0.15


def test_probe_with_controls_reports_three_scores():
    torch.manual_seed(0)
    trained, random_init = ProteinEncoder(CFG), ProteinEncoder(CFG)
    result = probe_with_controls(
        trained, random_init, TOK, seqs(), hydrophobic_fraction, layer=-1,
        device=torch.device("cpu"), seed=0,
    )  # fmt: skip
    assert set(result) == {"model", "random_init", "shuffled_labels"}
    assert result["shuffled_labels"] < 0.2


def test_ridge_probe_requires_enough_samples():
    with pytest.raises(ValueError, match="at least 10 samples"):
        fit_ridge_probe(np.zeros((5, 3)), np.zeros(5), seed=0)
