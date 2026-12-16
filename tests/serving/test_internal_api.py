import pytest
import torch
from fastapi.testclient import TestClient

from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.serving.app import create_app
from plm.serving.profile import ProfileService
from plm.train.checkpoint import CheckpointStore

CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=1, n_heads=4, d_ff=64, max_len=64)


@pytest.fixture
def client(tmp_path):
    store = CheckpointStore(tmp_path / "checkpoints", keep_last=5)
    for step in (1, 7):
        torch.manual_seed(step)
        store.save({"model": ProteinEncoder(CFG).state_dict()}, step)
    return TestClient(create_app(ProfileService(tmp_path, CFG, torch.device("cpu"))))


def test_health(client):
    assert client.get("/internal/health").json() == {"status": "ok"}


def test_checkpoints(client):
    body = client.get("/internal/checkpoints").json()
    assert [c["step"] for c in body] == [1, 7]
    assert set(body[0]) == {"step", "val_loss", "val_perplexity"}


def test_profile_returns_a_value_per_residue(client):
    r = client.post("/internal/profile", json={"sequence": "MKVLAAGIVG", "step": 7})
    assert r.status_code == 200
    assert set(r.json()) == {"sensitivity", "normalized"}
    assert len(r.json()["normalized"]) == 10


def test_profile_accepts_lowercase_sequences(client):
    r = client.post("/internal/profile", json={"sequence": "mkv", "step": 1})
    assert r.status_code == 200


def test_unknown_step_is_404_with_detail(client):
    r = client.post("/internal/profile", json={"sequence": "MKV", "step": 99})
    assert r.status_code == 404 and "step 99" in r.json()["detail"]


def test_bad_sequence_is_400_with_detail(client):
    r = client.post("/internal/profile", json={"sequence": "MKXV", "step": 1})
    assert r.status_code == 400 and "standard amino acids" in r.json()["detail"]


def test_too_long_sequence_is_400(client):
    r = client.post("/internal/profile", json={"sequence": "M" * 70, "step": 1})
    assert r.status_code == 400 and "too long" in r.json()["detail"]


def test_empty_sequence_fails_validation(client):
    assert client.post("/internal/profile", json={"sequence": "", "step": 1}).status_code == 422


def test_the_service_serves_no_static_files_or_public_routes(client):
    assert client.get("/").status_code == 404
    assert client.get("/data.json").status_code == 404
    assert client.post("/api/profile", json={"sequence": "MKV", "step": 1}).status_code == 404
