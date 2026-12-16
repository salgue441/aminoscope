import numpy as np
import pytest
import torch

from plm.data.dataset import (
    Batch,
    MaskedLMDataset,
    ResumableSampler,
    apply_mlm_masking,
    collate,
)
from plm.data.tokenizer import Tokenizer

TOK = Tokenizer()


class ListStore:
    def __init__(self, seqs):
        self.seqs = [np.array(s, dtype=np.uint8) for s in seqs]

    def __len__(self):
        return len(self.seqs)

    def __getitem__(self, i):
        return self.seqs[i]


def rng(seed=0):
    return np.random.default_rng(seed)


def test_masking_never_touches_special_tokens_and_labels_only_masked():
    ids = np.array(TOK.encode("ACDEFGHIKL" * 20))
    inputs, labels = apply_mlm_masking(ids, TOK, mask_prob=0.15, rng=rng())
    assert inputs[0] == TOK.cls_id and inputs[-1] == TOK.eos_id
    assert labels[0] == -100 and labels[-1] == -100
    selected = labels != -100
    assert selected.any()
    np.testing.assert_array_equal(labels[selected], ids[selected])
    np.testing.assert_array_equal(inputs[~selected], ids[~selected])


def test_masking_split_is_roughly_80_10_10():
    ids = np.array(TOK.encode("ACDEFGHIKL" * 2000))
    inputs, labels = apply_mlm_masking(ids, TOK, 0.15, rng(1))
    sel = labels != -100
    n = sel.sum()
    assert abs((inputs[sel] == TOK.mask_id).sum() / n - 0.8) < 0.03
    assert abs((inputs[sel] == ids[sel]).sum() / n - 0.1) < 0.03


def test_random_replacements_use_standard_amino_acids_only():
    ids = np.array(TOK.encode("A" * 5000))
    inputs, labels = apply_mlm_masking(ids, TOK, 0.5, rng(2))
    replaced = inputs[(labels != -100) & (inputs != TOK.mask_id)]
    assert set(replaced.tolist()) <= set(TOK.standard_amino_ids)


def test_masking_guarantees_at_least_one_target():
    ids = np.array(TOK.encode("ACD"))
    _, labels = apply_mlm_masking(ids, TOK, 0.0001, rng())
    assert (labels != -100).sum() >= 1


def test_masking_is_deterministic_for_seed():
    ids = np.array(TOK.encode("ACDEFGHIKL" * 5))
    a = apply_mlm_masking(ids, TOK, 0.15, rng(5))
    b = apply_mlm_masking(ids, TOK, 0.15, rng(5))
    np.testing.assert_array_equal(a[0], b[0])


def test_dataset_crops_long_sequences_to_max_len():
    store = ListStore([[5 + (i % 20) for i in range(300)]])
    ds = MaskedLMDataset(store, TOK, max_len=64, mask_prob=0.15, seed=0)
    item = ds[0]
    assert len(item["input_ids"]) == 64
    assert item["input_ids"][0] == TOK.cls_id and item["input_ids"][-1] == TOK.eos_id


def test_dataset_item_is_reproducible_per_index_and_epoch():
    store = ListStore([[5 + (i % 20) for i in range(300)]])
    ds = MaskedLMDataset(store, TOK, 64, 0.15, seed=0)
    ds.set_epoch(1)
    a = ds[0]["input_ids"]
    b = ds[0]["input_ids"]
    ds.set_epoch(2)
    c = ds[0]["input_ids"]
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, c)


def test_dataset_respects_index_subset():
    store = ListStore([[5] * 40, [6] * 40, [7] * 40])
    ds = MaskedLMDataset(store, TOK, 64, 0.15, seed=0, indices=np.array([2]))
    assert len(ds) == 1
    assert 7 in ds[0]["labels"][ds[0]["labels"] != -100]


def test_collate_pads_and_builds_attention_mask():
    items = [
        {"input_ids": np.array([1, 5, 2]), "labels": np.array([-100, 5, -100])},
        {"input_ids": np.array([1, 5, 6, 7, 2]), "labels": np.array([-100, -100, 6, -100, -100])},
    ]
    batch = collate(items, pad_id=0)
    assert isinstance(batch, Batch)
    assert batch.input_ids.shape == (2, 5)
    assert batch.input_ids[0, 3:].tolist() == [0, 0]
    assert batch.labels[0, 3:].tolist() == [-100, -100]
    assert batch.attention_mask.sum(dim=1).tolist() == [3, 5]
    assert batch.input_ids.dtype == torch.long


def test_sampler_is_a_permutation_and_epoch_dependent():
    s = ResumableSampler(10, seed=3)
    e0 = list(s.order(0))
    assert sorted(e0) == list(range(10))
    assert e0 != list(s.order(1))
    assert e0 == list(ResumableSampler(10, seed=3).order(0))


def test_sampler_resume_continues_from_position():
    s = ResumableSampler(10, seed=3)
    full = list(s.order(0))
    assert list(s.iter_from(epoch=0, position=4)) == full[4:]


def test_sampler_rejects_bad_position():
    with pytest.raises(ValueError, match="position"):
        list(ResumableSampler(5, 0).iter_from(0, 6))
