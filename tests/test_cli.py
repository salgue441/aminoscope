import random
import zipfile
from pathlib import Path

import pytest

from plm import cli

ROOT = Path(__file__).resolve().parents[1]
AA = "ACDEFGHIKLMNPQRSTVWY"
WT = "MKVLAAGIVGLLKVLAAGIVMKVLAAGIVGLLKVLAAGIV"


@pytest.fixture
def fasta(tmp_path):
    rng = random.Random(0)
    seqs = ("".join(rng.choice(AA) for _ in range(40)) for _ in range(40))
    path = tmp_path / "u.fasta"
    path.write_text("".join(f">UniRef50_{i}\n{s}\n" for i, s in enumerate(seqs)))
    return path


@pytest.fixture
def pg(tmp_path):
    csv = "mutant,mutated_sequence,DMS_score\n" + "\n".join(
        f"{WT[i]}{i + 1}A,x,{i % 7}" for i in range(len(WT)) if WT[i] != "A"
    )
    zpath = tmp_path / "pg.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("DMS_ProteinGym_substitutions/demo.csv", csv + "\n")
    ref = tmp_path / "ref.csv"
    ref.write_text(f"DMS_id,target_seq,includes_multiple_mutants\ndemo,{WT},False\n")
    return zpath, ref


def build(tmp_path, fasta, extra=()):
    args = ["build-data", "--fasta", str(fasta), "--out", str(tmp_path / "d"), *extra]
    return cli.main(args)


def test_hardware_command(capsys):
    assert cli.main(["hardware", "--device", "cpu"]) == 0
    assert "device=cpu" in capsys.readouterr().out


def test_build_data_command_prints_report(tmp_path, fasta, capsys):
    cfg = tmp_path / "data.yaml"
    cfg.write_text("min_length: 30\nval_fraction: 0.25\n")
    assert build(tmp_path, fasta, ["--config", str(cfg), "--limit", "30"]) == 0
    assert "seen=30" in capsys.readouterr().out


def test_train_then_eval_end_to_end(tmp_path, fasta, pg, capsys):
    cfg = tmp_path / "data.yaml"
    cfg.write_text("min_length: 30\nval_fraction: 0.6\n")
    build(tmp_path, fasta, ["--config", str(cfg)])
    run = tmp_path / "run"
    train_args = [
        "train", "--data", str(tmp_path / "d"), "--out", str(run), "--device", "cpu",
        "--model-config", str(ROOT / "configs/model/debug.yaml"),
        "--train-config", str(ROOT / "configs/train/debug.yaml"),
        "--max-steps", "6",
    ]  # fmt: skip
    assert cli.main(train_args) == 0
    zpath, ref = pg
    report = tmp_path / "report.md"
    eval_args = [
        "eval", "--run", str(run), "--zip", str(zpath), "--reference", str(ref),
        "--model-config", str(ROOT / "configs/model/debug.yaml"),
        "--device", "cpu", "--report", str(report),
    ]  # fmt: skip
    assert cli.main(eval_args) == 0
    text = report.read_text()
    assert "BLOSUM62" in text and "random-init" in text and "aminoscope" in text
    assert "Mean Spearman" in capsys.readouterr().out
    probe_args = [
        "probe", "--run", str(run), "--data", str(tmp_path / "d"), "--device", "cpu",
        "--model-config", str(ROOT / "configs/model/debug.yaml"),
        "--target", "net_charge", "--n-sequences", "12",
    ]  # fmt: skip
    assert cli.main(probe_args) == 0
    assert "shuffled_labels" in capsys.readouterr().out


def test_find_homologs_command_uses_mmseqs_adapter(tmp_path, fasta, pg, monkeypatch):
    build(tmp_path, fasta)
    _, ref = pg
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        Path(cmd[4]).write_text("demo\tUniRef50_0\t0.9\n")

    monkeypatch.setattr("plm.data.leakage._run_subprocess", fake_run)
    out = tmp_path / "ex"
    args = [
        "find-homologs", "--data", str(tmp_path / "d"), "--reference", str(ref),
        "--out", str(out), "--identities", "0.3", "0.5", "--workdir", str(tmp_path / "w"),
    ]  # fmt: skip
    assert cli.main(args) == 0
    assert (out / "exclude_30.txt").read_text().split() == ["UniRef50_0"]
    assert (out / "exclude_50.txt").read_text().split() == ["UniRef50_0"]
    assert len(calls) == 1  # a single MMseqs run serves both thresholds


def test_unknown_command_exits(capsys):
    with pytest.raises(SystemExit):
        cli.main(["nope"])


def test_find_homologs_accepts_memory_and_thread_options(tmp_path, fasta, pg, monkeypatch):
    build(tmp_path, fasta)
    seen = []

    def fake_run(cmd):
        seen.append(cmd)
        Path(cmd[4]).write_text("")

    monkeypatch.setattr("plm.data.leakage._run_subprocess", fake_run)
    args = [
        "find-homologs", "--data", str(tmp_path / "d"), "--reference", str(pg[1]),
        "--out", str(tmp_path / "ex"), "--workdir", str(tmp_path / "w"),
        "--memory-limit", "8G", "--threads", "3",
    ]  # fmt: skip
    assert cli.main(args) == 0
    cmd = seen[0]
    assert cmd[cmd.index("--split-memory-limit") + 1] == "8G"
    assert cmd[cmd.index("--threads") + 1] == "3"


def _saved_run(tmp_path):
    import dataclasses

    import torch

    from plm.model.config import PRESETS
    from plm.model.encoder import ProteinEncoder
    from plm.train.checkpoint import CheckpointStore

    cfg = dataclasses.replace(PRESETS["xs"], max_len=128)
    store = CheckpointStore(tmp_path / "run" / "checkpoints", keep_last=3)
    for step in (1, 2):
        torch.manual_seed(step)
        store.save({"model": ProteinEncoder(cfg).state_dict()}, step)
    model_yaml = tmp_path / "model.yaml"
    model_yaml.write_text("preset: xs\nmax_len: 128\n")
    return tmp_path / "run", model_yaml


def test_export_viewer_writes_a_static_site(tmp_path):
    import json

    run, model_yaml = _saved_run(tmp_path)
    out = tmp_path / "site"
    args = ["export-viewer", "--run", str(run), "--model-config", str(model_yaml)]
    assert cli.main([*args, "--out", str(out), "--device", "cpu"]) == 0
    data = json.loads((out / "data.json").read_text())
    assert [p["name"] for p in data["proteins"]] == [
        "1PGA"
    ]  # others exceed the 126-residue context
    assert set(data["proteins"][0]["profiles"]) == {"1", "2"}
    assert (out / "index.html").exists()


def test_serve_builds_the_app_and_hands_it_to_uvicorn(tmp_path, monkeypatch):
    run, model_yaml = _saved_run(tmp_path)
    captured = {}

    def fake_run(app, host, port):
        captured.update(app=app, host=host, port=port)

    monkeypatch.setattr("plm.cli.uvicorn.run", fake_run)
    args = ["serve", "--run", str(run), "--model-config", str(model_yaml), "--port", "9001"]
    assert cli.main([*args, "--device", "cpu"]) == 0
    assert captured["port"] == 9001 and captured["host"] == "127.0.0.1"
    assert captured["app"].title == "aminoscope"
