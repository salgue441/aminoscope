import json

import pytest
import torch
from fastapi.testclient import TestClient

from plm.api import create_app
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.train.checkpoint import CheckpointStore
from plm.viewer.export import export_site, load_examples
from plm.viewer.profile import ProfileService
from plm.viewer.structure import Structure

CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=1, n_heads=4, d_ff=64, max_len=64)


@pytest.fixture
def service(tmp_path):
    store = CheckpointStore(tmp_path / "checkpoints", keep_last=5)
    for step in (1, 7):
        torch.manual_seed(step)
        store.save({"model": ProteinEncoder(CFG).state_dict()}, step)
    return ProfileService(tmp_path, CFG, torch.device("cpu"))


@pytest.fixture
def client(service):
    return TestClient(create_app(service))


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_checkpoints_endpoint(client):
    assert [c["step"] for c in client.get("/api/checkpoints").json()] == [1, 7]


def test_profile_endpoint_returns_a_value_per_residue(client):
    r = client.post("/api/profile", json={"sequence": "MKVLAAGIVG", "step": 7})
    assert r.status_code == 200
    assert len(r.json()["normalized"]) == 10


def test_profile_unknown_step_is_404_and_bad_sequence_is_400(client):
    assert client.post("/api/profile", json={"sequence": "MKV", "step": 99}).status_code == 404
    assert client.post("/api/profile", json={"sequence": "MKXV", "step": 1}).status_code == 400


def test_profile_validates_payload_shape(client):
    assert client.post("/api/profile", json={"sequence": "", "step": 1}).status_code == 422


def test_data_json_is_built_once_from_examples(service):
    client = TestClient(create_app(service, examples={"demo": structure()}))
    first = client.get("/data.json").json()
    assert [p["name"] for p in first["proteins"]] == ["demo"]
    assert client.get("/data.json").json() == first


def test_data_json_defaults_to_bundled_examples(service):
    client = TestClient(create_app(service))
    names = [p["name"] for p in client.get("/data.json").json()["proteins"]]
    # the test model's 64-token context fits only the 56-residue GB1 domain
    assert names == ["1PGA"]


def test_root_serves_the_viewer(client):
    r = client.get("/")
    assert r.status_code == 200 and "<canvas" in r.text


def structure():
    import numpy as np

    coords = np.array([[0.0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 1]])
    return Structure("MKVL", coords, [1, 2, 3, 4])


def test_export_site_writes_static_viewer_and_data(service, tmp_path):
    out = tmp_path / "site"
    export_site(service, {"demo": structure()}, out)
    assert {p.name for p in out.iterdir()} == {"index.html", "app.js", "style.css", "data.json"}
    data = json.loads((out / "data.json").read_text())
    assert [c["step"] for c in data["checkpoints"]] == [1, 7]
    protein = data["proteins"][0]
    assert protein["name"] == "demo" and protein["sequence"] == "MKVL"
    assert len(protein["coords"]) == 4 and set(protein["profiles"]) == {"1", "7"}
    assert len(protein["profiles"]["1"]) == 4


def test_export_site_skips_proteins_longer_than_the_context(service, tmp_path):
    import numpy as np

    long = Structure("M" * 70, np.random.default_rng(0).normal(size=(70, 3)), list(range(70)))
    export_site(service, {"long": long, "ok": structure()}, tmp_path / "s")
    names = [p["name"] for p in json.loads((tmp_path / "s/data.json").read_text())["proteins"]]
    assert names == ["ok"]


def test_load_examples_reads_bundled_pdbs():
    examples = load_examples()
    assert {"1PGA", "1BTL", "1EMA"} <= set(examples)
    assert examples["1PGA"].sequence.startswith(
        "MTYKLILNGKTLKGETTTEAVDAATAEKVFKQYANDNGVDGEWTYDDATKTFTVTE"
    )
