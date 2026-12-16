import numpy as np
import pytest

from plm.viewer.structure import parse_ca_trace


def atom(serial, name, res, chain, num, x, y, z, alt=" ", icode=" ", record="ATOM  "):
    return (
        f"{record}{serial:5d} {name:<4}{alt}{res:>3} {chain}{num:4d}{icode}   "
        f"{x:8.3f}{y:8.3f}{z:8.3f}  1.00  0.00\n"
    )


PDB = (
    atom(1, "N", "MET", "A", 1, 0, 0, 0)
    + atom(2, "CA", "MET", "A", 1, 1.0, 2.0, 3.0)
    + atom(3, "CA", "LYS", "A", 2, 4.0, 5.0, 6.0)
    + atom(4, "CA", "GLY", "B", 1, 9, 9, 9)
    + atom(5, "O", "HOH", "A", 50, 7, 7, 7, record="HETATM")
    + "TER\n"
)


def test_extracts_ca_coordinates_and_sequence_of_first_chain():
    s = parse_ca_trace(PDB)
    assert s.sequence == "MK"
    np.testing.assert_allclose(s.coords, [[1, 2, 3], [4, 5, 6]])
    assert s.residue_numbers == [1, 2]


def test_ignores_alternate_locations_other_than_a():
    text = atom(1, "CA", "ALA", "A", 1, 0, 0, 0, alt="A") + atom(
        2, "CA", "ALA", "A", 1, 5, 5, 5, alt="B"
    )
    assert parse_ca_trace(text).coords.shape == (1, 3)


def test_stops_after_first_model():
    text = "MODEL        1\n" + atom(1, "CA", "ALA", "A", 1, 0, 0, 0) + "ENDMDL\nMODEL        2\n"
    text += atom(2, "CA", "GLY", "A", 1, 1, 1, 1) + "ENDMDL\n"
    assert parse_ca_trace(text).sequence == "A"


def test_selenomethionine_maps_to_methionine_and_unknown_is_skipped():
    text = atom(1, "CA", "MSE", "A", 1, 0, 0, 0) + atom(2, "CA", "UNK", "A", 2, 1, 1, 1)
    assert parse_ca_trace(text).sequence == "M"


def test_requested_chain_is_selected():
    assert parse_ca_trace(PDB, chain="B").sequence == "G"


def test_empty_structure_is_an_error():
    with pytest.raises(ValueError, match="no C-alpha"):
        parse_ca_trace("HEADER nothing\n")


def test_centered_and_scaled_to_unit_radius():
    s = parse_ca_trace(PDB).normalized()
    np.testing.assert_allclose(s.coords.mean(axis=0), 0, atol=1e-9)
    assert np.linalg.norm(s.coords, axis=1).max() == pytest.approx(1.0)
