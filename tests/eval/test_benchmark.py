import numpy as np
import pytest

from plm.eval.benchmark import AssayResult, evaluate_assays, to_markdown
from plm.eval.proteingym import Assay, AssayRow, Mutation


class Identity:
    """Scores each variant by its observed position, so Spearman is exactly 1."""

    def score(self, wild_type, variants):
        return np.array([m[0].position for m in variants], dtype=float)


def assay(aid, n=5, reverse=False):
    positions = range(1, n + 1)
    rows = [AssayRow((Mutation("A", p, "C"),), float(-p if reverse else p)) for p in positions]
    return Assay(aid, "A" * n, rows)


def test_evaluate_assays_reports_per_assay_spearman():
    results = evaluate_assays([assay("a"), assay("b", reverse=True)], Identity())
    assert [r.assay_id for r in results] == ["a", "b"]
    assert results[0].spearman == pytest.approx(1.0)
    assert results[1].spearman == pytest.approx(-1.0)
    assert results[0].n_variants == 5


def test_single_only_skips_multiple_mutants():
    multi = Assay(
        "m",
        "AAA",
        [
            AssayRow((Mutation("A", 1, "C"),), 1.0),
            AssayRow((Mutation("A", 1, "C"), Mutation("A", 2, "C")), 2.0),
            AssayRow((Mutation("A", 3, "C"),), 3.0),
        ],
    )
    (res,) = evaluate_assays([multi], Identity(), singles_only=True)
    assert res.n_variants == 2


def test_markdown_table_has_mean_row():
    table = to_markdown(
        {
            "model-a": [AssayResult("a", 5, 0.5), AssayResult("b", 5, 0.3)],
            "model-b": [AssayResult("a", 5, float("nan"))],
        }
    )
    lines = table.splitlines()
    assert lines[0].startswith("| Model")
    assert "0.400" in table and "n/a" in table
    assert len(lines) == 4
