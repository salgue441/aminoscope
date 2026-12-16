import numpy as np
import pytest
import torch

from plm.data.tokenizer import Tokenizer
from plm.eval.metrics import mean_spearman, spearman
from plm.eval.proteingym import Mutation
from plm.eval.scoring import Blosum62Scorer, MaskedMarginalScorer
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder

TOK = Tokenizer()
CFG = ModelConfig(vocab_size=30, d_model=32, n_layers=2, n_heads=4, d_ff=64, max_len=16)
WT = "MKVLAAGIVGLL"


@pytest.fixture
def scorer():
    torch.manual_seed(0)
    return MaskedMarginalScorer(ProteinEncoder(CFG), TOK, torch.device("cpu"), batch_size=4)


def manual(scorer, position, mt):
    ids = torch.tensor([TOK.encode(WT)])
    ids[0, position] = TOK.mask_id  # position is 1-based == index after <cls>
    with torch.no_grad():
        logp = scorer.model.eval()(ids, torch.ones_like(ids)).logits[0, position].log_softmax(-1)
    return (logp[TOK.token_to_id(mt)] - logp[TOK.token_to_id(WT[position - 1])]).item()


def test_single_mutation_matches_manual_masked_marginal(scorer):
    out = scorer.score(WT, [(Mutation("K", 2, "R"),)])
    assert out[0] == pytest.approx(manual(scorer, 2, "R"), abs=1e-5)


def test_synonymous_mutation_scores_zero(scorer):
    assert scorer.score(WT, [(Mutation("K", 2, "K"),)])[0] == pytest.approx(0.0, abs=1e-6)


def test_multiple_mutations_sum_independent_positions(scorer):
    both = scorer.score(WT, [(Mutation("K", 2, "R"), Mutation("V", 3, "L"))])[0]
    one = scorer.score(WT, [(Mutation("K", 2, "R"),), (Mutation("V", 3, "L"),)])
    assert both == pytest.approx(one.sum(), abs=1e-5)


def test_batches_across_many_positions(scorer):
    muts = [(Mutation(WT[i], i + 1, "A"),) for i in range(len(WT))]
    out = scorer.score(WT, muts)
    assert out.shape == (len(WT),)
    assert out[3] == pytest.approx(manual(scorer, 4, "A"), abs=1e-5)


def test_long_sequences_are_windowed_around_the_mutation(scorer):
    long_wt = "M" + "KVLAAGIVGL" * 6
    pos = 41
    out = scorer.score(long_wt, [(Mutation(long_wt[pos - 1], pos, "A"),)])
    window = CFG.max_len - 2
    lo = min(max(pos - 1 - window // 2, 0), len(long_wt) - window)
    ids = torch.tensor([TOK.encode(long_wt[lo : lo + window])])
    index = pos - 1 - lo + 1
    ids[0, index] = TOK.mask_id
    with torch.no_grad():
        logp = scorer.model(ids, torch.ones_like(ids)).logits[0, index].log_softmax(-1)
    expected = logp[TOK.token_to_id("A")] - logp[TOK.token_to_id(long_wt[pos - 1])]
    assert out[0] == pytest.approx(expected.item(), abs=1e-5)


def test_wildtype_mismatch_is_rejected(scorer):
    with pytest.raises(ValueError, match="wild-type"):
        scorer.score(WT, [(Mutation("A", 2, "R"),)])


def test_blosum_scores_known_pairs():
    s = Blosum62Scorer()
    out = s.score(
        "AKV", [(Mutation("A", 1, "A"),), (Mutation("K", 2, "R"),), (Mutation("V", 3, "W"),)]
    )
    assert out.tolist() == [4.0, 2.0, -3.0]


def test_spearman_perfect_and_inverse():
    assert spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)


def test_spearman_constant_input_is_nan():
    assert np.isnan(spearman([1, 1, 1], [1, 2, 3]))


def test_mean_spearman_ignores_nan():
    assert mean_spearman([0.5, float("nan"), 0.7]) == pytest.approx(0.6)


def test_mean_spearman_of_nothing_is_nan():
    assert np.isnan(mean_spearman([]))


def test_mutation_matrix_shape_and_wildtype_column_is_zero(scorer):
    matrix = scorer.mutation_matrix(WT)
    assert matrix.shape == (len(WT), 20)
    letters = "ACDEFGHIKLMNPQRSTVWY"
    for i, aa in enumerate(WT):
        assert matrix[i, letters.index(aa)] == pytest.approx(0.0, abs=1e-6)


def test_mutation_matrix_entries_match_single_scores(scorer):
    matrix = scorer.mutation_matrix(WT)
    letters = "ACDEFGHIKLMNPQRSTVWY"
    single = scorer.score(WT, [(Mutation("K", 2, "R"),)])[0]
    assert matrix[1, letters.index("R")] == pytest.approx(single, abs=1e-5)


def test_mutation_matrix_rejects_non_standard_letters(scorer):
    with pytest.raises(ValueError, match="standard amino acids"):
        scorer.mutation_matrix("MKXV")
