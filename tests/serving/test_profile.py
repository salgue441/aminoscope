import numpy as np
import pytest
import torch

from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.serving.profile import ProfileService, rank_normalize, residue_sensitivity
from plm.train.checkpoint import CheckpointStore

CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=1, n_heads=4, d_ff=64, max_len=32)
LETTERS = "ACDEFGHIKLMNPQRSTVWY"


def test_sensitivity_is_mean_loss_over_the_nineteen_substitutions():
    matrix = np.zeros((2, 20))
    matrix[0] = -1.0
    matrix[0, LETTERS.index("A")] = 0.0  # wild type column, excluded from the mean
    assert residue_sensitivity(matrix, "AC") == pytest.approx([1.0, 0.0])


def test_rank_normalize_spans_zero_to_one_and_handles_constants():
    out = rank_normalize(np.array([5.0, 1.0, 3.0]))
    assert out.tolist() == [1.0, 0.0, 0.5]
    assert rank_normalize(np.array([2.0, 2.0])).tolist() == [0.5, 0.5]
    assert rank_normalize(np.array([])).tolist() == []


@pytest.fixture
def run_dir(tmp_path):
    store = CheckpointStore(tmp_path / "checkpoints", keep_last=5)
    for step in (1, 5):
        torch.manual_seed(step)
        store.save({"model": ProteinEncoder(CFG).state_dict()}, step)
    (tmp_path / "metrics.jsonl").write_text(
        '{"step": 5, "val/loss": 2.5, "val/perplexity": 12.2}\n{"step": 5, "train/loss": 2.6}\n'
    )
    return tmp_path


def test_service_lists_steps_with_validation_metrics(run_dir):
    svc = ProfileService(run_dir, CFG, torch.device("cpu"))
    assert svc.checkpoints() == [
        {"step": 1, "val_loss": None, "val_perplexity": None},
        {"step": 5, "val_loss": 2.5, "val_perplexity": 12.2},
    ]


def test_service_without_metrics_file(tmp_path):
    store = CheckpointStore(tmp_path / "checkpoints")
    store.save({"model": ProteinEncoder(CFG).state_dict()}, 3)
    svc = ProfileService(tmp_path, CFG, torch.device("cpu"))
    assert svc.checkpoints()[0]["val_loss"] is None


def test_profile_has_one_value_per_residue_and_differs_between_checkpoints(run_dir):
    svc = ProfileService(run_dir, CFG, torch.device("cpu"))
    a = svc.profile("MKVLAAGIVG", 1)
    b = svc.profile("MKVLAAGIVG", 5)
    assert len(a["sensitivity"]) == len(a["normalized"]) == 10
    assert a["sensitivity"] != b["sensitivity"]
    assert 0.0 <= min(a["normalized"]) and max(a["normalized"]) <= 1.0


def test_profile_unknown_step_and_bad_sequence(run_dir):
    svc = ProfileService(run_dir, CFG, torch.device("cpu"))
    with pytest.raises(KeyError, match="step 99"):
        svc.profile("MKV", 99)
    with pytest.raises(ValueError, match="too long"):
        svc.profile("M" * 40, 1)
    with pytest.raises(ValueError, match="standard amino acids"):
        svc.profile("MKXV", 1)


def test_model_cache_is_bounded(run_dir):
    svc = ProfileService(run_dir, CFG, torch.device("cpu"), cache_size=1)
    svc.profile("MKV", 1)
    svc.profile("MKV", 5)
    assert len(svc._scorers) == 1


def test_cached_model_is_reused_and_marked_recent(run_dir):
    svc = ProfileService(run_dir, CFG, torch.device("cpu"), cache_size=2)
    svc.profile("MKV", 1)
    svc.profile("MKV", 5)
    first = svc._scorers[1]
    svc.profile("MKV", 1)  # hit: same object, now the most recently used
    assert svc._scorers[1] is first
    assert list(svc._scorers) == [5, 1]
