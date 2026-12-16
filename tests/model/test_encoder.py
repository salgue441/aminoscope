import pytest
import torch

from plm.model.config import PRESETS, ModelConfig
from plm.model.encoder import ProteinEncoder, masked_lm_loss
from plm.model.rotary import apply_rotary, rotary_tables

TINY = ModelConfig(vocab_size=30, d_model=32, n_layers=2, n_heads=4, d_ff=64, max_len=64)


def test_config_rejects_indivisible_heads():
    with pytest.raises(ValueError, match="divisible"):
        ModelConfig(vocab_size=30, d_model=30, n_layers=1, n_heads=4, d_ff=8, max_len=8)


def test_config_rejects_odd_head_dim():
    with pytest.raises(ValueError, match="even"):
        ModelConfig(vocab_size=30, d_model=12, n_layers=1, n_heads=4, d_ff=8, max_len=8)


def test_presets_param_counts_are_in_expected_range():
    counts = {k: ProteinEncoder(cfg).num_parameters() for k, cfg in PRESETS.items()}
    assert 5e6 < counts["xs"] < 12e6
    assert 18e6 < counts["s"] < 35e6
    assert 70e6 < counts["m"] < 100e6


def test_forward_shapes():
    model = ProteinEncoder(TINY)
    ids = torch.randint(5, 30, (3, 10))
    out = model(ids, torch.ones_like(ids))
    assert out.logits.shape == (3, 10, 30)
    assert out.hidden_states is None


def test_return_hidden_states_has_embedding_plus_every_layer():
    model = ProteinEncoder(TINY)
    ids = torch.randint(5, 30, (2, 6))
    out = model(ids, torch.ones_like(ids), return_hidden=True)
    assert len(out.hidden_states) == TINY.n_layers + 1
    assert out.hidden_states[-1].shape == (2, 6, 32)


def test_padding_does_not_change_real_positions():
    torch.manual_seed(0)
    model = ProteinEncoder(TINY).eval()
    ids = torch.randint(5, 30, (1, 8))
    short = model(ids, torch.ones_like(ids)).logits
    padded_ids = torch.cat([ids, torch.zeros(1, 5, dtype=torch.long)], dim=1)
    mask = torch.cat([torch.ones(1, 8), torch.zeros(1, 5)], dim=1).long()
    padded = model(padded_ids, mask).logits[:, :8]
    torch.testing.assert_close(short, padded, atol=1e-5, rtol=1e-4)


def test_output_head_is_tied_to_embeddings():
    model = ProteinEncoder(TINY)
    assert model.lm_head.weight is model.embed.weight


def test_rejects_sequences_longer_than_max_len():
    model = ProteinEncoder(TINY)
    ids = torch.randint(5, 30, (1, 65))
    with pytest.raises(ValueError, match="max_len"):
        model(ids, torch.ones_like(ids))


def test_rotary_scores_depend_only_on_relative_offset():
    cos, sin = rotary_tables(seq_len=16, head_dim=8)
    q = torch.randn(1, 1, 1, 8).expand(1, 1, 16, 8)
    k = torch.randn(1, 1, 1, 8).expand(1, 1, 16, 8)
    qr, kr = apply_rotary(q, cos, sin), apply_rotary(k, cos, sin)
    scores = (qr @ kr.transpose(-1, -2))[0, 0]
    torch.testing.assert_close(scores[2, 5], scores[7, 10], atol=1e-5, rtol=1e-4)


def test_rotary_preserves_norm():
    cos, sin = rotary_tables(8, 8)
    x = torch.randn(1, 2, 8, 8)
    torch.testing.assert_close(apply_rotary(x, cos, sin).norm(dim=-1), x.norm(dim=-1))


def test_loss_ignores_unlabelled_positions():
    logits = torch.zeros(1, 3, 4)
    labels = torch.tensor([[-100, 2, -100]])
    assert masked_lm_loss(logits, labels).item() == pytest.approx(
        torch.log(torch.tensor(4.0)).item()
    )


def test_loss_is_zero_when_no_targets():
    assert masked_lm_loss(torch.randn(1, 3, 4), torch.full((1, 3), -100)).item() == 0.0


def test_model_can_overfit_one_batch():
    torch.manual_seed(0)
    model = ProteinEncoder(TINY)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3)
    ids = torch.randint(5, 30, (4, 12))
    labels = ids.clone()
    inputs = ids.clone()
    inputs[:, ::3] = 3
    labels[inputs != 3] = -100
    first = last = None
    for _ in range(60):
        loss = masked_lm_loss(model(inputs, torch.ones_like(ids)).logits, labels)
        opt.zero_grad()
        loss.backward()
        opt.step()
        first = first if first is not None else loss.item()
        last = loss.item()
    assert last < first * 0.5
