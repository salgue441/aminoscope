"""Command-line interface: ``plm <command>``."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import uvicorn

from plm.api import create_app
from plm.config import DataConfig, EvalConfig, load_yaml, model_config, train_config
from plm.data.leakage import MMseqsSearcher
from plm.data.tokenizer import Tokenizer
from plm.eval.benchmark import to_markdown
from plm.eval.proteingym import load_reference
from plm.utils.hardware import inspect_hardware, resolve_device
from plm.viewer.export import export_site, load_examples
from plm.viewer.profile import ProfileService
from plm.workflows import (
    PROBE_TARGETS,
    build_data,
    compute_exclusions,
    evaluate_checkpoint,
    probe_checkpoints,
    train_run,
)

_CONFIGS = Path(__file__).resolve().parents[2] / "configs"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="plm", description="Aminoscope protein language models")
    sub = parser.add_subparsers(dest="command", required=True)

    hw = sub.add_parser("hardware", help="report device and memory")
    hw.add_argument("--device", default="auto")

    bd = sub.add_parser("build-data", help="filter, split and shard a FASTA file")
    bd.add_argument("--fasta", type=Path, required=True)
    bd.add_argument("--out", type=Path, required=True)
    bd.add_argument("--config", type=Path, default=_CONFIGS / "data/default.yaml")
    bd.add_argument("--limit", type=int, default=None)

    fh = sub.add_parser("find-homologs", help="list training ids homologous to ProteinGym targets")
    fh.add_argument("--data", type=Path, required=True)
    fh.add_argument("--reference", type=Path, required=True)
    fh.add_argument("--out", type=Path, required=True)
    fh.add_argument("--workdir", type=Path, required=True)
    fh.add_argument("--identities", type=float, nargs="+", default=[0.3, 0.5])
    fh.add_argument("--threads", type=int, default=8)
    fh.add_argument("--memory-limit", default="24G", help="MMseqs2 --split-memory-limit")

    tr = sub.add_parser("train", help="train (or resume) a model")
    tr.add_argument("--data", type=Path, required=True)
    tr.add_argument("--out", type=Path, required=True)
    tr.add_argument("--model-config", type=Path, default=_CONFIGS / "model/xs.yaml")
    tr.add_argument("--train-config", type=Path, default=_CONFIGS / "train/xs.yaml")
    tr.add_argument("--device", default="auto")
    tr.add_argument("--exclude", type=Path, default=None)
    tr.add_argument("--max-steps", type=int, default=None, help="override total_steps")

    ev = sub.add_parser("eval", help="score ProteinGym with a checkpoint and baselines")
    ev.add_argument("--run", type=Path, required=True)
    ev.add_argument("--zip", type=Path, required=True)
    ev.add_argument("--reference", type=Path, required=True)
    ev.add_argument("--model-config", type=Path, default=_CONFIGS / "model/xs.yaml")
    ev.add_argument("--eval-config", type=Path, default=_CONFIGS / "eval/default.yaml")
    ev.add_argument("--device", default="auto")
    ev.add_argument("--report", type=Path, default=None)

    pr = sub.add_parser("probe", help="linear probes with controls across checkpoints")
    pr.add_argument("--run", type=Path, required=True)
    pr.add_argument("--data", type=Path, required=True)
    pr.add_argument("--model-config", type=Path, default=_CONFIGS / "model/xs.yaml")
    pr.add_argument("--target", choices=sorted(PROBE_TARGETS), default="hydrophobic_fraction")
    pr.add_argument("--layer", type=int, default=-1)
    pr.add_argument("--n-sequences", type=int, default=500)
    pr.add_argument("--device", default="auto")

    sv = sub.add_parser("serve", help="serve the CPU-only API and 3D viewer")
    sv.add_argument("--run", type=Path, required=True)
    sv.add_argument("--model-config", type=Path, default=_CONFIGS / "model/xs.yaml")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--device", default="cpu")

    xv = sub.add_parser("export-viewer", help="bake the viewer and its data into a static site")
    xv.add_argument("--run", type=Path, required=True)
    xv.add_argument("--out", type=Path, required=True)
    xv.add_argument("--model-config", type=Path, default=_CONFIGS / "model/xs.yaml")
    xv.add_argument("--device", default="cpu")
    return parser


def _cmd_hardware(args: argparse.Namespace) -> int:
    print(inspect_hardware(args.device).summary())
    return 0


def _cmd_build_data(args: argparse.Namespace) -> int:
    config = DataConfig.from_dict(load_yaml(args.config))
    report = build_data(args.fasta, args.out, config, args.limit)
    print(f"seen={report.seen} dropped={report.dropped} train={report.train} val={report.val}")
    return 0


def _cmd_find_homologs(args: argparse.Namespace) -> int:
    queries = {name: e.target_seq for name, e in load_reference(args.reference).items()}
    searcher = MMseqsSearcher(args.workdir, threads=args.threads, memory_limit=args.memory_limit)
    paths = compute_exclusions(args.data, queries, searcher, args.identities, args.out)
    for path in paths:
        print(f"{path}: {len(path.read_text().split())} ids")
    return 0


def _cmd_train(args: argparse.Namespace) -> int:
    vocab = Tokenizer().vocab_size
    model_cfg = model_config(load_yaml(args.model_config), vocab)
    run = train_config(load_yaml(args.train_config))
    if args.max_steps is not None:
        trainer_cfg = replace(
            run.trainer,
            total_steps=args.max_steps,
            warmup_steps=min(run.trainer.warmup_steps, args.max_steps),
        )
        run = replace(run, trainer=trainer_cfg)
    trainer = train_run(
        args.data, args.out, model_cfg, run, resolve_device(args.device), args.exclude
    )
    print(f"finished at step {trainer.step}")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    model_cfg = model_config(load_yaml(args.model_config), Tokenizer().vocab_size)
    cfg = EvalConfig.from_dict(load_yaml(args.eval_config))
    results = evaluate_checkpoint(
        args.run,
        model_cfg,
        args.zip,
        args.reference,
        resolve_device(args.device),
        batch_size=cfg.batch_size,
        singles_only=cfg.singles_only,
        max_assays=cfg.max_assays,
    )
    table = to_markdown(results)
    print(table)
    if args.report:
        args.report.write_text(table + "\n")
    return 0


def _cmd_probe(args: argparse.Namespace) -> int:
    model_cfg = model_config(load_yaml(args.model_config), Tokenizer().vocab_size)
    results = probe_checkpoints(
        args.run,
        args.data,
        model_cfg,
        args.target,
        resolve_device(args.device),
        layer=args.layer,
        n_sequences=args.n_sequences,
    )
    print("step\tmodel\trandom_init\tshuffled_labels")
    for step, r in results.items():
        print(f"{step}\t{r['model']:.3f}\t{r['random_init']:.3f}\t{r['shuffled_labels']:.3f}")
    return 0


def _profile_service(args: argparse.Namespace) -> ProfileService:
    model_cfg = model_config(load_yaml(args.model_config), Tokenizer().vocab_size)
    return ProfileService(args.run, model_cfg, resolve_device(args.device))


def _cmd_serve(args: argparse.Namespace) -> int:
    uvicorn.run(create_app(_profile_service(args)), host=args.host, port=args.port)
    return 0


def _cmd_export_viewer(args: argparse.Namespace) -> int:
    export_site(_profile_service(args), load_examples(), args.out)
    print(f"wrote static viewer to {args.out}")
    return 0


_COMMANDS = {
    "serve": _cmd_serve,
    "export-viewer": _cmd_export_viewer,
    "probe": _cmd_probe,
    "hardware": _cmd_hardware,
    "build-data": _cmd_build_data,
    "find-homologs": _cmd_find_homologs,
    "train": _cmd_train,
    "eval": _cmd_eval,
}


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return _COMMANDS[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
