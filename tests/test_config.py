import dataclasses

import pytest

from plm.config import DataConfig, EvalConfig, RunConfig, load_yaml, model_config, train_config


def write(tmp_path, text):
    path = tmp_path / "c.yaml"
    path.write_text(text)
    return path


def test_load_yaml_returns_mapping(tmp_path):
    assert load_yaml(write(tmp_path, "a: 1\nb: [1, 2]\n")) == {"a": 1, "b": [1, 2]}


def test_load_yaml_rejects_non_mapping(tmp_path):
    with pytest.raises(ValueError, match="mapping"):
        load_yaml(write(tmp_path, "- 1\n- 2\n"))


def test_data_config_applies_defaults_and_overrides():
    cfg = DataConfig.from_dict({"min_length": 10, "max_length": 50})
    assert (cfg.min_length, cfg.max_length) == (10, 50)
    assert cfg.val_fraction == DataConfig.from_dict({}).val_fraction


def test_unknown_keys_are_rejected():
    with pytest.raises(ValueError, match="unknown.*bogus"):
        DataConfig.from_dict({"bogus": 1})


def test_model_config_from_preset_with_overrides():
    cfg = model_config({"preset": "xs", "max_len": 64, "dropout": 0.1}, vocab_size=30)
    assert (cfg.max_len, cfg.dropout, cfg.vocab_size) == (64, 0.1, 30)
    assert cfg.d_model == 256


def test_model_config_unknown_preset():
    with pytest.raises(ValueError, match="preset"):
        model_config({"preset": "xxl"}, vocab_size=30)


def test_train_config_splits_run_level_keys():
    run = train_config(
        {"batch_size": 2, "total_steps": 5, "warmup_steps": 1, "peak_lr": 1e-3, "mask_prob": 0.2}
    )
    assert isinstance(run, RunConfig)
    assert run.mask_prob == 0.2 and run.trainer.batch_size == 2
    assert run.milestones == 8 and run.keep_last == 3


def test_eval_config_defaults():
    assert dataclasses.asdict(EvalConfig.from_dict({})) == {
        "singles_only": True,
        "max_assays": 0,
        "batch_size": 16,
    }


def test_shipped_configs_all_load():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "configs"
    DataConfig.from_dict(load_yaml(root / "data/default.yaml"))
    EvalConfig.from_dict(load_yaml(root / "eval/default.yaml"))
    for name in ("xs", "s", "m", "debug"):
        model_config(load_yaml(root / f"model/{name}.yaml"), 30)
    for name in ("xs", "debug"):
        train_config(load_yaml(root / f"train/{name}.yaml"))
