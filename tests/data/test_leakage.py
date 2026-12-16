from pathlib import Path

import pytest

from plm.data.leakage import (
    MMseqsSearcher,
    homolog_exclusion_ids,
    kept_indices,
    parse_hits,
)


def test_parse_hits_applies_identity_threshold():
    text = "q1\tt1\t0.95\nq1\tt2\t0.40\nq2\tt3\t0.55\n"
    assert parse_hits(text, min_identity=0.5) == {"t1": 0.95, "t3": 0.55}


def test_parse_hits_keeps_the_best_identity_per_target():
    assert parse_hits("q1\tt\t0.4\nq2\tt\t0.9\nq3\tt\t0.6\n", 0.3) == {"t": 0.9}


def test_parse_hits_ignores_blank_and_malformed_lines():
    assert parse_hits("\nbad line\nq\tt\t0.9\n", 0.5) == {"t": 0.9}


class FakeRunner:
    def __init__(self, output: str):
        self.output = output
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str]) -> None:
        self.calls.append(cmd)
        Path(cmd[4]).write_text(self.output)


def test_searcher_builds_expected_command_and_parses_output(tmp_path):
    runner = FakeRunner("q\tt9\t0.8\n")
    searcher = MMseqsSearcher(runner=runner, workdir=tmp_path)
    hits = searcher.search({"q": "MKV"}, {"t9": "MKV", "t1": "AAA"}, min_identity=0.5)
    assert hits == {"t9": 0.8}
    cmd = runner.calls[0]
    assert cmd[:2] == ["mmseqs", "easy-search"]
    assert "--min-seq-id" in cmd and cmd[cmd.index("--min-seq-id") + 1] == "0.5"
    assert (tmp_path / "query.fasta").read_text() == ">q\nMKV\n"


def test_searcher_rejects_empty_inputs(tmp_path):
    searcher = MMseqsSearcher(runner=FakeRunner(""), workdir=tmp_path)
    with pytest.raises(ValueError, match="empty"):
        searcher.search({}, {"t": "A"}, 0.3)


class StubSearcher:
    calls = 0

    def search(self, queries, targets, min_identity):
        type(self).calls += 1
        return {"a30": 0.35, "b50": 0.6}


def test_homolog_exclusion_ids_uses_searcher_per_threshold():
    targets = {"a30": "A", "b50": "B", "c": "C"}
    out = homolog_exclusion_ids(
        {"q": "M"}, list(targets.items()), StubSearcher(), identities=(0.3, 0.5)
    )
    assert out == {0.3: {"a30", "b50"}, 0.5: {"b50"}}
    assert StubSearcher.calls == 1  # one search at the lowest threshold serves all


def test_kept_indices_drops_excluded_ids():
    assert kept_indices(["a", "b", "c", "d"], {"b", "d"}).tolist() == [0, 2]


def test_kept_indices_with_nothing_excluded():
    assert kept_indices(["a", "b"], set()).tolist() == [0, 1]


def test_searcher_streams_targets_from_an_iterable(tmp_path):
    runner = FakeRunner("q\tt1\t0.9\n")
    searcher = MMseqsSearcher(runner=runner, workdir=tmp_path)
    pairs = iter([("t1", "MKV"), ("t2", "AAA")])
    assert searcher.search({"q": "MKV"}, pairs, 0.5) == {"t1": 0.9}
    assert (tmp_path / "target.fasta").read_text() == ">t1\nMKV\n>t2\nAAA\n"


def test_searcher_rejects_empty_target_stream(tmp_path):
    searcher = MMseqsSearcher(runner=FakeRunner(""), workdir=tmp_path)
    with pytest.raises(ValueError, match="empty"):
        searcher.search({"q": "M"}, iter([]), 0.5)


def test_searcher_lifts_mmseqs_hit_caps_so_homologs_are_not_truncated(tmp_path):
    runner = FakeRunner("")
    MMseqsSearcher(runner=runner, workdir=tmp_path).search({"q": "M"}, {"t": "M"}, 0.3)
    cmd = runner.calls[0]
    assert int(cmd[cmd.index("--max-seqs") + 1]) >= 100_000


def test_searcher_passes_memory_limit_to_mmseqs(tmp_path):
    runner = FakeRunner("")
    searcher = MMseqsSearcher(runner=runner, workdir=tmp_path, memory_limit="20G")
    searcher.search({"q": "M"}, {"t": "M"}, 0.3)
    cmd = runner.calls[0]
    assert cmd[cmd.index("--split-memory-limit") + 1] == "20G"
