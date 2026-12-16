import io
import zipfile

import pytest

from plm.eval.proteingym import (
    Assay,
    Mutation,
    load_assay_from_zip,
    load_reference,
    parse_mutations,
    read_assay,
)

CSV = "mutant,mutated_sequence,DMS_score,DMS_score_bin\nA1C,CKV,0.5,1\nK2R:V3L,ARL,-1.0,0\n"


def test_parse_single_mutation():
    assert parse_mutations("A12C") == (Mutation("A", 12, "C"),)


def test_parse_multiple_mutations():
    assert parse_mutations("A1C:D22E") == (Mutation("A", 1, "C"), Mutation("D", 22, "E"))


@pytest.mark.parametrize("bad", ["", "12C", "AxC", "A1", "A1C:"])
def test_parse_rejects_malformed(bad):
    with pytest.raises(ValueError, match="mutation"):
        parse_mutations(bad)


def test_read_assay_parses_rows():
    assay = read_assay("demo", io.StringIO(CSV), target_sequence="AKV")
    assert isinstance(assay, Assay)
    assert assay.rows[0].mutations == (Mutation("A", 1, "C"),)
    assert assay.rows[0].score == 0.5
    assert assay.n_single == 1


def test_assay_rejects_wildtype_mismatch():
    with pytest.raises(ValueError, match="wild-type"):
        read_assay("demo", io.StringIO(CSV), target_sequence="GKV")


def test_load_from_zip(tmp_path):
    path = tmp_path / "pg.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("DMS_ProteinGym_substitutions/demo.csv", CSV)
    assay = load_assay_from_zip(path, "demo", "AKV")
    assert assay.id == "demo" and len(assay.rows) == 2


def test_load_from_zip_missing_assay(tmp_path):
    path = tmp_path / "pg.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("DMS_ProteinGym_substitutions/other.csv", CSV)
    with pytest.raises(KeyError, match="demo"):
        load_assay_from_zip(path, "demo", "AKV")


def test_load_reference(tmp_path):
    ref = tmp_path / "ref.csv"
    ref.write_text("DMS_id,target_seq,includes_multiple_mutants\ndemo,AKV,False\nm,MK,True\n")
    table = load_reference(ref)
    assert table["demo"].target_seq == "AKV" and not table["demo"].has_multiple
    assert table["m"].has_multiple


def test_load_reference_parses_flag_when_column_has_missing_values(tmp_path):
    ref = tmp_path / "ref.csv"
    ref.write_text("DMS_id,target_seq,includes_multiple_mutants\na,AK,False\nb,MK,\nc,MV,True\n")
    table = load_reference(ref)
    assert [table[k].has_multiple for k in "abc"] == [False, False, True]
