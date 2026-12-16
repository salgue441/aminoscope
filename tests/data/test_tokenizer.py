import pytest

from plm.data.tokenizer import Tokenizer


@pytest.fixture
def tok() -> Tokenizer:
    return Tokenizer()


def test_special_tokens_have_fixed_ids(tok):
    assert (tok.pad_id, tok.cls_id, tok.eos_id, tok.mask_id, tok.unk_id) == (0, 1, 2, 3, 4)


def test_vocab_has_specials_and_all_amino_letters(tok):
    assert tok.vocab_size == 5 + 25
    assert len({tok.token_to_id(c) for c in "ACDEFGHIKLMNPQRSTVWY"}) == 20


def test_encode_wraps_with_cls_and_eos(tok):
    ids = tok.encode("MKV")
    assert ids[0] == tok.cls_id and ids[-1] == tok.eos_id
    assert len(ids) == 5


def test_roundtrip(tok):
    assert tok.decode(tok.encode("MKTAYIAKQR")) == "MKTAYIAKQR"


def test_lowercase_is_normalised(tok):
    assert tok.encode("mkv") == tok.encode("MKV")


def test_unknown_character_maps_to_unk(tok):
    assert tok.encode("M*V")[2] == tok.unk_id


def test_encode_without_specials(tok):
    assert len(tok.encode("MKV", add_special=False)) == 3


def test_decode_skips_special_tokens(tok):
    assert tok.decode([tok.cls_id, tok.token_to_id("A"), tok.pad_id, tok.eos_id]) == "A"


def test_decode_rejects_out_of_range_id(tok):
    with pytest.raises(ValueError, match="out of range"):
        tok.decode([999])


def test_standard_amino_ids_are_the_first_twenty_letters(tok):
    assert tok.standard_amino_ids == [tok.token_to_id(c) for c in "ACDEFGHIKLMNPQRSTVWY"]
