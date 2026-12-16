"""Amino-acid tokenizer with a fixed, versioned vocabulary."""

from __future__ import annotations

from collections.abc import Iterable

SPECIAL_TOKENS = ("<pad>", "<cls>", "<eos>", "<mask>", "<unk>")
STANDARD_AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"
EXTENDED_AMINO_ACIDS = "BXZUO"


class Tokenizer:
    """Maps residue letters to ids; ids 0-4 are reserved for special tokens."""

    def __init__(self) -> None:
        letters = STANDARD_AMINO_ACIDS + EXTENDED_AMINO_ACIDS
        self._tokens = list(SPECIAL_TOKENS) + list(letters)
        self._index = {token: i for i, token in enumerate(self._tokens)}
        self.pad_id, self.cls_id, self.eos_id, self.mask_id, self.unk_id = range(5)

    @property
    def vocab_size(self) -> int:
        return len(self._tokens)

    @property
    def standard_amino_ids(self) -> list[int]:
        return [self._index[c] for c in STANDARD_AMINO_ACIDS]

    def token_to_id(self, token: str) -> int:
        return self._index.get(token.upper(), self.unk_id)

    def encode(self, sequence: str, add_special: bool = True) -> list[int]:
        ids = [self.token_to_id(c) for c in sequence]
        return [self.cls_id, *ids, self.eos_id] if add_special else ids

    def decode(self, ids: Iterable[int]) -> str:
        out = []
        for i in ids:
            if not 0 <= i < self.vocab_size:
                raise ValueError(f"token id {i} out of range")
            if i >= len(SPECIAL_TOKENS):
                out.append(self._tokens[i])
        return "".join(out)
