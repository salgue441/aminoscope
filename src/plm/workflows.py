"""Application services that wire the pure components together.

The command-line interface is a thin layer over these functions.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import torch

from plm.config import DataConfig, RunConfig
from plm.data.build import BuildReport, build_split_shards
from plm.data.dataset import MaskedLMDataset
from plm.data.fasta import iter_fasta
from plm.data.filters import FilterConfig, SequenceFilter
from plm.data.leakage import HomologSearcher, homolog_exclusion_ids, kept_indices
from plm.data.shards import Manifest, ShardReader
from plm.data.split import ClusterSplitter
from plm.data.tokenizer import Tokenizer
from plm.eval.benchmark import AssayResult, evaluate_assays
from plm.eval.probes import hydrophobic_fraction, net_charge, probe_with_controls
from plm.eval.proteingym import load_assay_from_zip, load_reference
from plm.eval.scoring import Blosum62Scorer, MaskedMarginalScorer
from plm.model.config import ModelConfig
from plm.model.encoder import ProteinEncoder
from plm.train.checkpoint import CheckpointStore, log_spaced_steps
from plm.train.tracking import JsonlSink
from plm.train.trainer import Trainer


def build_data(
    fasta: Path, out_dir: Path, config: DataConfig, limit: int | None = None
) -> BuildReport:
    seq_filter = SequenceFilter(
        FilterConfig(config.min_length, config.max_length, config.max_ambiguous_fraction)
    )
    return build_split_shards(
        iter_fasta(fasta, limit=limit),
        out_dir=out_dir,
        tokenizer=Tokenizer(),
        seq_filter=seq_filter,
        splitter=ClusterSplitter(config.val_fraction, config.seed),
        release=config.release,
        max_residues_per_shard=config.shard_residues,
    )


def _open_split(
    data_dir: Path, split: str, with_ids: bool = False
) -> tuple[ShardReader, list[str] | None]:
    """Open a verified split; ids are loaded only on request (they are large at scale)."""
    manifest = Manifest.load(data_dir / split / "manifest.json")
    manifest.verify(data_dir / split)
    reader = ShardReader(data_dir / split, manifest.shards)
    if not with_ids:
        return reader, None
    ids = (data_dir / split / "ids.txt").read_text().split()
    if len(ids) != len(reader):
        raise ValueError(
            f"ids.txt has {len(ids)} entries but the {split} shards hold {len(reader)} sequences"
        )
    return reader, ids


class _TrainSequences:
    """Re-iterable (id, sequence) stream over a split, decoded lazily."""

    def __init__(self, reader: ShardReader, ids: list[str], tokenizer: Tokenizer) -> None:
        self._reader, self._ids, self._tok = reader, ids, tokenizer

    def __iter__(self):
        for i, name in enumerate(self._ids):
            yield name, self._tok.decode(self._reader[i].tolist())


def compute_exclusions(
    data_dir: Path,
    queries: Mapping[str, str],
    searcher: HomologSearcher,
    identities: Sequence[float],
    out_dir: Path,
) -> list[Path]:
    """Write the training ids homologous to ``queries`` at each identity threshold."""
    reader, ids = _open_split(data_dir, "train", with_ids=True)
    targets = _TrainSequences(reader, ids, Tokenizer())
    hits = homolog_exclusion_ids(queries, targets, searcher, tuple(identities))
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for identity in identities:
        path = out_dir / f"exclude_{round(identity * 100)}.txt"
        path.write_text("".join(f"{name}\n" for name in sorted(hits[identity])))
        paths.append(path)
    return paths


def train_run(
    data_dir: Path,
    out_dir: Path,
    model_config: ModelConfig,
    run: RunConfig,
    device: torch.device,
    exclude_file: Path | None = None,
) -> Trainer:
    tok = Tokenizer()
    train_store, train_ids = _open_split(data_dir, "train", with_ids=exclude_file is not None)
    excluded = set(exclude_file.read_text().split()) if exclude_file else set()
    indices = kept_indices(train_ids, excluded) if excluded else None
    seed = run.trainer.seed
    train_ds = MaskedLMDataset(
        train_store, tok, model_config.max_len, run.mask_prob, seed, indices=indices
    )
    val_store, _ = _open_split(data_dir, "val")
    val_ds = (
        MaskedLMDataset(val_store, tok, model_config.max_len, run.mask_prob, seed + 1)
        if len(val_store)
        else None
    )
    torch.manual_seed(seed)
    store = CheckpointStore(
        out_dir / "checkpoints",
        keep_last=run.keep_last,
        permanent_steps=set(log_spaced_steps(run.trainer.total_steps, run.milestones)),
    )
    trainer = Trainer(
        ProteinEncoder(model_config),
        train_ds,
        val_ds,
        run.trainer,
        store,
        JsonlSink(out_dir / "metrics.jsonl"),
        device,
        tok.pad_id,
    )
    trainer.fit()
    return trainer


def evaluate_checkpoint(
    run_dir: Path,
    model_config: ModelConfig,
    proteingym_zip: Path,
    reference_csv: Path,
    device: torch.device,
    batch_size: int = 16,
    singles_only: bool = True,
    max_assays: int = 0,
) -> dict[str, list[AssayResult]]:
    state = CheckpointStore(run_dir / "checkpoints").load_latest()
    if state is None:
        raise FileNotFoundError(f"no checkpoint under {run_dir / 'checkpoints'}")
    tok = Tokenizer()
    trained = ProteinEncoder(model_config)
    trained.load_state_dict(state["model"])
    torch.manual_seed(0)
    random_init = ProteinEncoder(model_config)

    reference = load_reference(reference_csv)
    names = list(reference)[: max_assays or None]
    assays = [load_assay_from_zip(proteingym_zip, n, reference[n].target_seq) for n in names]

    scorers = {
        "aminoscope": MaskedMarginalScorer(trained, tok, device, batch_size),
        "random-init": MaskedMarginalScorer(random_init, tok, device, batch_size),
        "BLOSUM62": Blosum62Scorer(),
    }
    return {
        name: evaluate_assays(assays, scorer, singles_only=singles_only)
        for name, scorer in scorers.items()
    }


PROBE_TARGETS = {"hydrophobic_fraction": hydrophobic_fraction, "net_charge": net_charge}


def probe_checkpoints(
    run_dir: Path,
    data_dir: Path,
    model_config: ModelConfig,
    target: str,
    device: torch.device,
    layer: int = -1,
    n_sequences: int = 500,
    seed: int = 0,
) -> dict[int, dict[str, float]]:
    """Probe every saved checkpoint, so emergence across training can be plotted."""
    if target not in PROBE_TARGETS:
        raise ValueError(
            f"unknown probe target {target!r}; expected one of {sorted(PROBE_TARGETS)}"
        )
    tok = Tokenizer()
    reader, _ = _open_split(data_dir, "val")
    count = min(n_sequences, len(reader))
    sequences = [tok.decode(reader[i].tolist())[: model_config.max_len - 2] for i in range(count)]
    torch.manual_seed(seed)
    random_init = ProteinEncoder(model_config)
    store = CheckpointStore(run_dir / "checkpoints")
    results = {}
    for step in store.steps():
        model = ProteinEncoder(model_config)
        model.load_state_dict(store.load(step)["model"])
        results[step] = probe_with_controls(
            model, random_init, tok, sequences, PROBE_TARGETS[target], layer, device, seed
        )
    return results
