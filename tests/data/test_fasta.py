import gzip

import pytest

from plm.data.fasta import FastaRecord, iter_fasta, parse_fasta_lines


def test_parse_multiline_records():
    lines = [">a desc one", "MKV", "LLA", ">b", "GG"]
    assert list(parse_fasta_lines(lines)) == [
        FastaRecord("a", "desc one", "MKVLLA"),
        FastaRecord("b", "", "GG"),
    ]


def test_blank_lines_are_ignored():
    assert [r.sequence for r in parse_fasta_lines([">a", "", "MK", ""])] == ["MK"]


def test_empty_input_yields_nothing():
    assert list(parse_fasta_lines([])) == []


def test_sequence_before_header_is_an_error():
    with pytest.raises(ValueError, match="before first header"):
        list(parse_fasta_lines(["MKV", ">a"]))


def test_iter_fasta_reads_plain_and_gzip(tmp_path):
    text = ">x one\nMKV\n>y\nAAA\n"
    plain = tmp_path / "s.fasta"
    plain.write_text(text)
    zipped = tmp_path / "s.fasta.gz"
    with gzip.open(zipped, "wt") as fh:
        fh.write(text)
    assert [r.id for r in iter_fasta(plain)] == ["x", "y"]
    assert [r.id for r in iter_fasta(zipped)] == ["x", "y"]


def test_iter_fasta_limit(tmp_path):
    path = tmp_path / "s.fasta"
    path.write_text(">a\nM\n>b\nK\n>c\nV\n")
    assert [r.id for r in iter_fasta(path, limit=2)] == ["a", "b"]
