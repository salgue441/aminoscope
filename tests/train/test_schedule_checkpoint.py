import pytest
import torch

from plm.train.checkpoint import CheckpointStore, log_spaced_steps
from plm.train.schedule import warmup_cosine


def test_schedule_warms_up_linearly():
    assert warmup_cosine(0, 10, 100, 1.0) == pytest.approx(0.1)
    assert warmup_cosine(9, 10, 100, 1.0) == pytest.approx(1.0)


def test_schedule_decays_to_floor():
    assert warmup_cosine(100, 10, 100, 1.0, min_ratio=0.1) == pytest.approx(0.1)
    assert warmup_cosine(500, 10, 100, 1.0, min_ratio=0.1) == pytest.approx(0.1)


def test_schedule_midpoint_is_halfway():
    assert warmup_cosine(55, 10, 100, 1.0, min_ratio=0.0) == pytest.approx(0.5, abs=0.01)


def test_schedule_rejects_bad_arguments():
    with pytest.raises(ValueError, match="warmup"):
        warmup_cosine(0, 100, 50, 1.0)


def test_log_spaced_steps_are_sorted_unique_and_bounded():
    steps = log_spaced_steps(total_steps=10_000, count=8)
    assert steps == sorted(set(steps))
    assert steps[0] >= 1 and steps[-1] == 10_000
    assert len(steps) <= 8


def test_log_spaced_steps_grow_geometrically():
    steps = log_spaced_steps(10_000, 5)
    ratios = [b / a for a, b in zip(steps, steps[1:], strict=False)]
    assert max(ratios) / min(ratios) < 2.5


def state(step):
    return {"step": step, "w": torch.tensor([float(step)])}


def test_save_and_load_latest(tmp_path):
    store = CheckpointStore(tmp_path, keep_last=2)
    store.save(state(10), 10)
    store.save(state(20), 20)
    assert store.load_latest()["step"] == 20


def test_load_latest_returns_none_when_empty(tmp_path):
    assert CheckpointStore(tmp_path).load_latest() is None


def test_rolling_prunes_but_keeps_permanent_steps(tmp_path):
    store = CheckpointStore(tmp_path, keep_last=2, permanent_steps={10})
    for s in (10, 20, 30, 40):
        store.save(state(s), s)
    assert store.steps() == [10, 30, 40]


def test_load_specific_step(tmp_path):
    store = CheckpointStore(tmp_path, keep_last=5)
    store.save(state(5), 5)
    assert store.load(5)["step"] == 5
    with pytest.raises(FileNotFoundError):
        store.load(6)


def test_no_partial_file_is_left_behind(tmp_path):
    store = CheckpointStore(tmp_path)
    store.save(state(1), 1)
    assert not list(tmp_path.glob("*.tmp"))


def test_keep_last_must_be_positive(tmp_path):
    with pytest.raises(ValueError, match="keep_last"):
        CheckpointStore(tmp_path, keep_last=0)


def test_permanent_steps_are_exposed(tmp_path):
    assert CheckpointStore(tmp_path, permanent_steps={3, 9}).permanent_steps == {3, 9}


def test_load_latest_falls_back_when_newest_is_corrupt(tmp_path):
    store = CheckpointStore(tmp_path, keep_last=3)
    store.save(state(10), 10)
    store.save(state(20), 20)
    (tmp_path / "step-00000020.pt").write_bytes(b"truncated")
    assert store.load_latest()["step"] == 10


def test_load_latest_raises_when_every_checkpoint_is_corrupt(tmp_path):
    store = CheckpointStore(tmp_path)
    store.save(state(1), 1)
    (tmp_path / "step-00000001.pt").write_bytes(b"x")
    with pytest.raises(RuntimeError, match="no readable checkpoint"):
        store.load_latest()
