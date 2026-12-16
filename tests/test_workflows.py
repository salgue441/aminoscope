import random
import zipfile

import pytest
import torch

from plm.config import DataConfig, RunConfig
from plm.data.shards import Manifest
from plm.model.config import ModelConfig
from plm.train.trainer import TrainConfig
from plm.workflows import (
    build_data,
    compute_exclusions,
    evaluate_checkpoint,
    probe_checkpoints,
    train_run,
)

AA = "ACDEFGHIKLMNPQRSTVWY"
MODEL = ModelConfig(vocab_size=30, d_model=32, n_layers=1, n_heads=4, d_ff=64, max_len=48)


def random_protein(rng, n=40):
    return "".join(rng.choice(AA) for _ in range(n))


@pytest.fixture
def fasta(tmp_path):
    rng = random.Random(0)
    path = tmp_path / "u.fasta"
    path.write_text("".join(f">UniRef50_{i} x\n{random_protein(rng)}\n" for i in range(60)))
    return path


@pytest.fixture
def data_dir(tmp_path, fasta):
    cfg = DataConfig(min_length=30, max_length=100, val_fraction=0.2, seed=1, shard_residues=500)
    report = build_data(fasta, tmp_path / "data", cfg)
    assert report.train + report.val == 60
    return tmp_path / "data"


def run_cfg(steps=4):
    trainer = TrainConfig(
        batch_size=4, total_steps=steps, warmup_steps=1, peak_lr=1e-3,
        log_every=1, eval_every=2, checkpoint_every=2,
    )  # fmt: skip
    return RunConfig(trainer=trainer, mask_prob=0.15, milestones=3, keep_last=2)


def test_build_data_limit(tmp_path, fasta):
    report = build_data(fasta, tmp_path / "d", DataConfig(min_length=30), limit=10)
    assert report.seen == 10


def test_train_run_trains_and_writes_checkpoints_and_metrics(tmp_path, data_dir):
    out = tmp_path / "run"
    trainer = train_run(data_dir, out, MODEL, run_cfg(), torch.device("cpu"))
    assert trainer.step == 4
    assert (out / "metrics.jsonl").exists()
    assert 4 in trainer.store.steps()


def test_train_run_resumes_from_existing_checkpoints(tmp_path, data_dir):
    out = tmp_path / "run"
    train_run(data_dir, out, MODEL, run_cfg(steps=2), torch.device("cpu"))
    again = train_run(data_dir, out, MODEL, run_cfg(steps=4), torch.device("cpu"))
    assert again.step == 4


def test_train_run_rejects_corrupted_shards(tmp_path, data_dir):
    manifest = Manifest.load(data_dir / "train" / "manifest.json")
    (data_dir / "train" / manifest.shards[0].tokens_file).write_bytes(b"junk")
    with pytest.raises(ValueError, match="hash mismatch"):
        train_run(data_dir, tmp_path / "run", MODEL, run_cfg(), torch.device("cpu"))


class FirstHit:
    def search(self, queries, targets, min_identity):
        return {next(iter(targets))}


def test_compute_exclusions_writes_one_file_per_identity(tmp_path, data_dir):
    out = compute_exclusions(
        data_dir, {"q": "M" * 40}, FirstHit(), identities=(0.3, 0.5), out_dir=tmp_path / "ex"
    )
    assert sorted(p.name for p in out) == ["exclude_30.txt", "exclude_50.txt"]
    ids = out[0].read_text().split()
    assert len(ids) == 1 and ids[0].startswith("UniRef50_")


def test_train_run_honours_exclusion_file(tmp_path, data_dir):
    ids = (data_dir / "train" / "ids.txt").read_text().split()
    excl = tmp_path / "ex.txt"
    excl.write_text("\n".join(ids[:-8]))
    trainer = train_run(
        data_dir, tmp_path / "run", MODEL, run_cfg(), torch.device("cpu"), exclude_file=excl
    )
    assert len(trainer.train_ds) == 8


def test_evaluate_checkpoint_reports_model_and_baselines(tmp_path, data_dir):
    out = tmp_path / "run"
    train_run(data_dir, out, MODEL, run_cfg(), torch.device("cpu"))
    wt = "MKVLAAGIVGLLKVLAAGIV"
    csv = "mutant,mutated_sequence,DMS_score\n" + "\n".join(
        f"{wt[i]}{i + 1}A,x,{i % 5}" for i in range(len(wt)) if wt[i] != "A"
    )
    zpath = tmp_path / "pg.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("DMS_ProteinGym_substitutions/demo.csv", csv + "\n")
    ref = tmp_path / "ref.csv"
    ref.write_text(f"DMS_id,target_seq,includes_multiple_mutants\ndemo,{wt},False\n")
    results = evaluate_checkpoint(out, MODEL, zpath, ref, torch.device("cpu"), batch_size=4)
    assert set(results) == {"aminoscope", "random-init", "BLOSUM62"}
    assert results["aminoscope"][0].assay_id == "demo"


def test_probe_checkpoints_scans_every_saved_step(tmp_path, data_dir):
    out = tmp_path / "run"
    train_run(data_dir, out, MODEL, run_cfg(), torch.device("cpu"))
    result = probe_checkpoints(
        out, data_dir, MODEL, "hydrophobic_fraction", torch.device("cpu"), n_sequences=40
    )
    assert sorted(result) == [2, 4]
    assert set(result[4]) == {"model", "random_init", "shuffled_labels"}


def test_probe_checkpoints_rejects_unknown_target(tmp_path, data_dir):
    with pytest.raises(ValueError, match="target"):
        probe_checkpoints(tmp_path, data_dir, MODEL, "nope", torch.device("cpu"))
