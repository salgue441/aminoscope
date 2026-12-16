import pytest
import torch

from plm.utils.hardware import HardwareReport, inspect_hardware, resolve_device


def test_resolve_device_cpu_is_always_available():
    assert resolve_device("cpu") == torch.device("cpu")


def test_resolve_device_auto_returns_a_usable_device():
    device = resolve_device("auto")
    assert device.type in {"cpu", "cuda", "mps"}
    torch.zeros(1, device=device)


def test_resolve_device_rejects_unknown_name():
    with pytest.raises(ValueError, match="unknown device"):
        resolve_device("tpu")


def test_resolve_device_rejects_unavailable_backend(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    with pytest.raises(RuntimeError, match="cuda is not available"):
        resolve_device("cuda")


def test_inspect_hardware_reports_cpu_and_memory():
    report = inspect_hardware(probe_size=64)
    assert isinstance(report, HardwareReport)
    assert report.cpu_count >= 1
    assert report.memory_gb > 0
    assert report.matmul_gflops > 0


def test_report_summary_names_the_device():
    report = inspect_hardware(device="cpu", probe_size=64)
    assert "cpu" in report.summary()


def test_auto_prefers_cuda_then_mps_then_cpu(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    assert resolve_device("auto").type == "cuda"
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
    assert resolve_device("auto").type == "mps"
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
    assert resolve_device("auto").type == "cpu"


def test_resolve_device_rejects_unavailable_mps(monkeypatch):
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
    with pytest.raises(RuntimeError, match="mps is not available"):
        resolve_device("mps")
