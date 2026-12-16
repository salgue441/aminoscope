import pytest

from plm.data.filters import FilterConfig, SequenceFilter


def make(**kw) -> SequenceFilter:
    return SequenceFilter(FilterConfig(**kw))


def test_accepts_clean_sequence_in_range():
    assert make(min_length=3, max_length=10).accepts("MKVLA")


@pytest.mark.parametrize("seq", ["MK", "M" * 11])
def test_rejects_out_of_range_length(seq):
    assert not make(min_length=3, max_length=10).accepts(seq)


def test_rejects_too_many_ambiguous_residues():
    f = make(min_length=1, max_length=100, max_ambiguous_fraction=0.1)
    assert f.accepts("A" * 9 + "X")
    assert not f.accepts("A" * 8 + "XX")


def test_rejects_invalid_characters():
    assert not make(min_length=1, max_length=10).accepts("MK*V")


def test_rejects_empty():
    assert not make(min_length=0, max_length=10).accepts("")


def test_lowercase_is_accepted():
    assert make(min_length=1, max_length=10).accepts("mkv")


def test_config_validates_bounds():
    with pytest.raises(ValueError, match="min_length"):
        FilterConfig(min_length=10, max_length=5)
    with pytest.raises(ValueError, match="max_ambiguous_fraction"):
        FilterConfig(max_ambiguous_fraction=1.5)
