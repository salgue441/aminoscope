import pytest

from plm.data.split import ClusterSplitter


def test_assignment_is_deterministic():
    s = ClusterSplitter(val_fraction=0.1, seed=1)
    assert s.assign("UniRef50_A") == s.assign("UniRef50_A")


def test_seed_changes_assignment():
    ids = [f"id{i}" for i in range(500)]
    a = [ClusterSplitter(0.5, seed=1).assign(i) for i in ids]
    b = [ClusterSplitter(0.5, seed=2).assign(i) for i in ids]
    assert a != b


def test_fraction_is_approximately_respected():
    s = ClusterSplitter(val_fraction=0.1, seed=0)
    val = sum(s.assign(f"id{i}") == "val" for i in range(20000))
    assert 0.08 < val / 20000 < 0.12


def test_zero_and_one_fractions():
    assert ClusterSplitter(0.0, 0).assign("a") == "train"
    assert ClusterSplitter(1.0, 0).assign("a") == "val"


def test_invalid_fraction():
    with pytest.raises(ValueError, match="val_fraction"):
        ClusterSplitter(-0.1, 0)
