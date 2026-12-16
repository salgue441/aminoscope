import dataclasses
import json

import numpy as np
import pytest
import torch

from plm.data.dataset import MaskedLMDataset
from plm.data.tokenizer import Tokenizer
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.train.checkpoint import CheckpointStore
from plm.train.tracking import JsonlSink, MemorySink
from plm.train.trainer import TrainConfig, Trainer

TOK = Tokenizer()
CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=2, n_heads=4, d_ff=64, max_len=32)


class Store:
    def __init__(self, n=24):
        rng = np.random.default_rng(0)
        self.seqs = [rng.integers(5, 25, size=20).astype(np.uint8) for _ in range(n)]

    def __len__(self):
        return len(self.seqs)

    def __getitem__(self, i):
        return self.seqs[i]


def make_trainer(tmp_path, steps=6, sink=None, val=True, permanent=None, dropout=0.0, **overrides):
    torch.manual_seed(0)
    cfg = TrainConfig(
        batch_size=4,
        total_steps=steps,
        warmup_steps=2,
        peak_lr=2e-3,
        log_every=1,
        eval_every=3,
        checkpoint_every=3,
        seed=0,
        **overrides,
    )
    ds = MaskedLMDataset(Store(), TOK, 32, 0.15, seed=0)
    vds = MaskedLMDataset(Store(8), TOK, 32, 0.15, seed=1) if val else None
    return Trainer(
        ProteinEncoder(dataclasses.replace(CFG, dropout=dropout)),
        ds,
        vds,
        cfg,
        CheckpointStore(tmp_path / "ckpt", keep_last=2, permanent_steps=permanent),
        sink or MemorySink(),
        device=torch.device("cpu"),
        pad_id=TOK.pad_id,
    )


def params(trainer):
    return torch.cat([p.detach().flatten() for p in trainer.model.parameters()])


def test_training_reduces_loss(tmp_path):
    sink = MemorySink()
    make_trainer(tmp_path, steps=30, sink=sink).fit()
    losses = [m["train/loss"] for _, m in sink.records if "train/loss" in m]
    assert np.mean(losses[-5:]) < np.mean(losses[:5])


def test_resume_reproduces_uninterrupted_run(tmp_path):
    straight = make_trainer(tmp_path / "a", steps=6)
    straight.fit()

    first = make_trainer(tmp_path / "b", steps=6)
    first.fit(stop_at=3)
    resumed = make_trainer(tmp_path / "b", steps=6)
    resumed.fit()
    assert resumed.step == 6
    torch.testing.assert_close(params(straight), params(resumed))


def test_checkpoints_written_at_interval_and_end(tmp_path):
    t = make_trainer(tmp_path, steps=6)
    t.fit()
    assert t.store.steps() == [3, 6]


def test_fit_is_a_noop_when_already_finished(tmp_path):
    t = make_trainer(tmp_path, steps=3)
    t.fit()
    before = params(t).clone()
    again = make_trainer(tmp_path, steps=3)
    again.fit()
    torch.testing.assert_close(before, params(again))


def test_eval_metrics_are_logged(tmp_path):
    sink = MemorySink()
    make_trainer(tmp_path, sink=sink).fit()
    evals = [m for _, m in sink.records if "val/loss" in m]
    assert len(evals) == 2
    assert evals[0]["val/perplexity"] == pytest.approx(np.exp(evals[0]["val/loss"]))


def test_training_without_validation_set(tmp_path):
    sink = MemorySink()
    make_trainer(tmp_path, sink=sink, val=False).fit()
    assert not any("val/loss" in m for _, m in sink.records)


def test_gradient_accumulation_consumes_more_samples_per_step(tmp_path):
    t = make_trainer(tmp_path, steps=2, grad_accum=2)
    t.fit()
    assert t.epoch * 24 + t.position == 2 * 4 * 2


def test_epoch_rolls_over(tmp_path):
    t = make_trainer(tmp_path, steps=8)  # 8 steps * 4 = 32 samples > 24
    t.fit()
    assert t.epoch == 1 and t.position == 8


def test_learning_rate_follows_schedule(tmp_path):
    sink = MemorySink()
    make_trainer(tmp_path, steps=4, sink=sink).fit()
    lrs = [m["train/lr"] for _, m in sink.records if "train/lr" in m]
    assert lrs[0] < lrs[1] and lrs[-1] < max(lrs)


def test_config_validation():
    with pytest.raises(ValueError, match="batch_size"):
        TrainConfig(batch_size=0, total_steps=1, warmup_steps=0, peak_lr=1e-3)


def test_jsonl_sink_writes_one_line_per_record(tmp_path):
    path = tmp_path / "m.jsonl"
    sink = JsonlSink(path)
    sink.log(1, {"a": 1.0})
    sink.log(2, {"a": 2.0})
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows == [{"step": 1, "a": 1.0}, {"step": 2, "a": 2.0}]


def test_milestone_steps_are_checkpointed_even_off_the_interval(tmp_path):
    t = make_trainer(tmp_path, steps=6, permanent={1, 4})
    t.fit()
    assert t.store.steps() == [1, 4, 3, 6] or t.store.steps() == [1, 3, 4, 6]


def test_resume_is_exact_with_dropout_so_rng_state_matters(tmp_path):
    straight = make_trainer(tmp_path / "a", steps=6, dropout=0.2)
    straight.fit()
    make_trainer(tmp_path / "b", steps=6, dropout=0.2).fit(stop_at=3)
    resumed = make_trainer(tmp_path / "b", steps=6, dropout=0.2)
    resumed.fit()
    torch.testing.assert_close(params(straight), params(resumed))


def test_fit_with_stop_at_zero_trains_nothing(tmp_path):
    t = make_trainer(tmp_path, steps=6)
    t.fit(stop_at=0)
    assert t.step == 0 and t.store.steps() == []


@pytest.mark.parametrize(
    "change", [{"steps": 10}, {"grad_accum": 2}, {"seed": 5}], ids=["total_steps", "accum", "seed"]
)
def test_resume_rejects_incompatible_config(tmp_path, change):
    make_trainer(tmp_path, steps=6).fit(stop_at=3)
    steps = change.pop("steps", 6)
    other = make_trainer(tmp_path, steps=steps, **{k: v for k, v in change.items() if k != "seed"})
    if "seed" in change:
        other.cfg = dataclasses.replace(other.cfg, seed=change["seed"])
    with pytest.raises(ValueError, match="incompatible"):
        other.fit()


def test_resume_rejects_different_training_set_size(tmp_path):
    make_trainer(tmp_path, steps=6).fit(stop_at=3)
    other = make_trainer(tmp_path, steps=6)
    other.train_ds = MaskedLMDataset(Store(10), TOK, 32, 0.15, seed=0)
    with pytest.raises(ValueError, match="incompatible"):
        other.fit()


def test_validation_uses_a_fixed_subsample(tmp_path):
    class Counting(MaskedLMDataset):
        calls = 0

        def __getitem__(self, i):
            type(self).calls += 1
            return super().__getitem__(i)

    t = make_trainer(tmp_path, steps=1, eval_samples=3)
    t.val_ds = Counting(Store(8), TOK, 32, 0.15, seed=1)
    t.evaluate()
    assert Counting.calls == 3
