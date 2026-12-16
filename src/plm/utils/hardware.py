"""Hardware inspection and device selection (the DevicePolicy port)."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

import torch

_KNOWN_DEVICES = {"auto", "cpu", "cuda", "mps"}


def resolve_device(name: str = "auto") -> torch.device:
    """Map a configured device name to a usable torch device."""
    if name not in _KNOWN_DEVICES:
        raise ValueError(f"unknown device {name!r}; expected one of {sorted(_KNOWN_DEVICES)}")
    if name == "auto":
        return torch.device(_best_available())
    if name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("cuda is not available on this machine")
    if name == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("mps is not available on this machine")
    return torch.device(name)


def _best_available() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


@dataclass(frozen=True)
class HardwareReport:
    device: str
    device_name: str
    cpu_count: int
    memory_gb: float
    matmul_gflops: float

    def summary(self) -> str:
        return (
            f"device={self.device} ({self.device_name}) cpus={self.cpu_count} "
            f"ram={self.memory_gb:.1f}GB matmul={self.matmul_gflops:.0f} GFLOP/s"
        )


def inspect_hardware(device: str = "auto", probe_size: int = 1024) -> HardwareReport:
    """Describe the machine and time a small matmul as a rough speed probe."""
    torch_device = resolve_device(device)
    return HardwareReport(
        device=torch_device.type,
        device_name=_device_name(torch_device),
        cpu_count=os.cpu_count() or 1,
        memory_gb=_total_memory_gb(),
        matmul_gflops=_matmul_gflops(torch_device, probe_size),
    )


def _device_name(device: torch.device) -> str:
    if device.type == "cuda":
        return torch.cuda.get_device_name(device)
    return device.type


def _total_memory_gb() -> float:
    pages = os.sysconf("SC_PHYS_PAGES")
    page_size = os.sysconf("SC_PAGE_SIZE")
    return pages * page_size / 1024**3


def _matmul_gflops(device: torch.device, size: int, repeats: int = 5) -> float:
    a = torch.randn(size, size, device=device)
    b = torch.randn(size, size, device=device)
    _ = a @ b  # warm-up
    _synchronize(device)
    start = time.perf_counter()
    for _ in range(repeats):
        a @ b
    _synchronize(device)
    elapsed = time.perf_counter() - start
    return 2 * size**3 * repeats / elapsed / 1e9


def _synchronize(device: torch.device) -> None:
    if device.type == "cuda":
        torch.cuda.synchronize(device)


if __name__ == "__main__":
    print(inspect_hardware().summary())
