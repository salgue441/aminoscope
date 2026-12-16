"""Resumable masked-LM trainer.

Resume is exact because the data order depends only on (seed, epoch, position) and the
checkpoint stores model, optimizer, position and RNG state.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

import numpy as np
import torch

from plm.data.dataset import Batch, MaskedLMDataset, ResumableSampler, collate
from plm.model.encoder import ProteinEncoder, masked_lm_loss
from plm.train.checkpoint import CheckpointStore
from plm.train.schedule import warmup_cosine
from plm.train.tracking import MetricsSink


@dataclass(frozen=True)
class TrainConfig:
    batch_size: int
    total_steps: int
    warmup_steps: int
    peak_lr: float
    weight_decay: float = 0.01
    grad_clip: float = 1.0
    grad_accum: int = 1
    log_every: int = 10
    eval_every: int = 500
    checkpoint_every: int = 500
    seed: int = 0
    amp: bool = False
    eval_samples: int = 2000  # fixed validation subsample; 0 = whole split

    def __post_init__(self) -> None:
        for name in ("batch_size", "total_steps", "grad_accum", "log_every"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1")


class Trainer:
    def __init__(
        self,
        model: ProteinEncoder,
        train_ds: MaskedLMDataset,
        val_ds: MaskedLMDataset | None,
        config: TrainConfig,
        store: CheckpointStore,
        sink: MetricsSink,
        device: torch.device,
        pad_id: int,
    ) -> None:
        self.model = model.to(device)
        self.train_ds, self.val_ds = train_ds, val_ds
        self.cfg, self.store, self.sink = config, store, sink
        self.device, self.pad_id = device, pad_id
        self.optimizer = self._build_optimizer()
        self.sampler = ResumableSampler(len(train_ds), config.seed)
        self.step = self.epoch = self.position = 0
        self._order = self.sampler.order(0)

    def _build_optimizer(self) -> torch.optim.AdamW:
        decay = [p for p in self.model.parameters() if p.dim() >= 2]
        no_decay = [p for p in self.model.parameters() if p.dim() < 2]
        groups = [
            {"params": decay, "weight_decay": self.cfg.weight_decay},
            {"params": no_decay, "weight_decay": 0.0},
        ]
        return torch.optim.AdamW(groups, lr=self.cfg.peak_lr, betas=(0.9, 0.98))

    # ---- state -----------------------------------------------------------------
    def _state(self) -> dict:
        return {
            "model": self.model.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "step": self.step,
            "epoch": self.epoch,
            "position": self.position,
            "rng": torch.get_rng_state(),
            "n_train": len(self.train_ds),
            "train_config": asdict(self.cfg),
        }

    _RESUME_KEYS = ("batch_size", "grad_accum", "total_steps", "warmup_steps", "peak_lr", "seed")

    def _check_compatible(self, state: dict) -> None:
        saved, now = state["train_config"], asdict(self.cfg)
        changed = [k for k in self._RESUME_KEYS if saved.get(k) != now[k]]
        if changed:
            raise ValueError(f"incompatible resume: {changed} differ from the checkpoint")
        if state.get("n_train") != len(self.train_ds):
            raise ValueError(
                "incompatible resume: training set size changed "
                f"({state.get('n_train')} -> {len(self.train_ds)}); data order would differ"
            )

    def _restore(self, state: dict) -> None:
        self._check_compatible(state)
        self.model.load_state_dict(state["model"])
        self.optimizer.load_state_dict(state["optimizer"])
        self.step, self.epoch, self.position = state["step"], state["epoch"], state["position"]
        torch.set_rng_state(state["rng"])
        self._order = self.sampler.order(self.epoch)

    # ---- data ------------------------------------------------------------------
    def _next_batch(self) -> Batch:
        items = []
        for _ in range(self.cfg.batch_size):
            if self.position >= len(self._order):
                self.epoch, self.position = self.epoch + 1, 0
                self._order = self.sampler.order(self.epoch)
            self.train_ds.set_epoch(self.epoch)
            items.append(self.train_ds[int(self._order[self.position])])
            self.position += 1
        return collate(items, self.pad_id).to(self.device)

    # ---- loop ------------------------------------------------------------------
    def fit(self, stop_at: int | None = None) -> None:
        """Train until ``stop_at`` (an absolute step, not a delta) or ``total_steps``."""
        latest = self.store.load_latest()
        if latest is not None:
            self._restore(latest)
        target = self.cfg.total_steps if stop_at is None else min(stop_at, self.cfg.total_steps)
        while self.step < target:
            self._train_step()
            if self.step % self.cfg.eval_every == 0 and self.val_ds is not None:
                self.sink.log(self.step, self.evaluate())
            milestone = self.step in self.store.permanent_steps
            if self.step % self.cfg.checkpoint_every == 0 or self.step == target or milestone:
                self.store.save(self._state(), self.step)

    def _train_step(self) -> None:
        cfg = self.cfg
        lr = warmup_cosine(self.step, cfg.warmup_steps, cfg.total_steps, cfg.peak_lr)
        for group in self.optimizer.param_groups:
            group["lr"] = lr
        self.model.train()
        started = time.perf_counter()
        total_loss, tokens = 0.0, 0
        for _ in range(cfg.grad_accum):
            batch = self._next_batch()
            with torch.autocast(self.device.type, dtype=torch.bfloat16, enabled=cfg.amp):
                logits = self.model(batch.input_ids, batch.attention_mask).logits
            loss = masked_lm_loss(logits.float(), batch.labels)
            (loss / cfg.grad_accum).backward()
            total_loss += loss.item() / cfg.grad_accum
            tokens += int(batch.attention_mask.sum())
        grad_norm = torch.nn.utils.clip_grad_norm_(self.model.parameters(), cfg.grad_clip)
        self.optimizer.step()
        self.optimizer.zero_grad(set_to_none=True)
        self.step += 1
        if self.step % cfg.log_every == 0:
            self.sink.log(
                self.step,
                {
                    "train/loss": total_loss,
                    "train/lr": lr,
                    "train/grad_norm": float(grad_norm),
                    "train/tokens_per_sec": tokens / (time.perf_counter() - started),
                },
            )

    def _eval_indices(self) -> np.ndarray:
        """A fixed, seeded subsample so every evaluation scores the same sequences."""
        assert self.val_ds is not None
        order = np.random.default_rng(self.cfg.seed).permutation(len(self.val_ds))
        return order[: self.cfg.eval_samples] if self.cfg.eval_samples else order

    @torch.no_grad()
    def evaluate(self) -> dict[str, float]:
        assert self.val_ds is not None
        self.model.eval()
        self.val_ds.set_epoch(0)
        total, count = 0.0, 0
        chosen = self._eval_indices()
        for start in range(0, len(chosen), self.cfg.batch_size):
            picked = chosen[start : start + self.cfg.batch_size]
            batch = collate([self.val_ds[int(i)] for i in picked], self.pad_id)
            batch = batch.to(self.device)
            n = int((batch.labels != -100).sum())
            logits = self.model(batch.input_ids, batch.attention_mask).logits
            total += masked_lm_loss(logits.float(), batch.labels).item() * n
            count += n
        loss = total / max(count, 1)
        return {"val/loss": loss, "val/perplexity": float(np.exp(loss))}
