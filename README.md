<div align="center">

# 🔬 aminoscope

**Protein language models trained from scratch: leakage-controlled evaluation, honest baselines, and a 3D viewer that shows what the model learns as it trains.**

![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c?logo=pytorch&logoColor=white)
![Tests](https://img.shields.io/badge/tests-215%20passing-2ea44f)
![Coverage](https://img.shields.io/badge/branch%20coverage-99%25-2ea44f)
![Data](https://img.shields.io/badge/data-UniRef50%20%C2%B7%20ProteinGym-8957e5)

<img src="assets/chain.svg" alt="Animated protein chain coloured from N to C terminus" width="100%">

<sub>Illustration only: a stylised residue chain, coloured N → C terminus.</sub>

</div>

---

## Watch a model learn

Drag the checkpoint slider and every residue of a real structure recolours by how strongly the model
expects substitutions there to be penalised. Left: an untrained network (step 1). Right: the same
network after 20,000 steps on UniRef50. Structure shown: TEM-1 β-lactamase (PDB 1BTL).

<table>
<tr>
<td width="50%"><img src="assets/viewer-step-1.png" alt="Viewer at training step 1"><br><sub><b>Step 1</b>: untrained network</sub></td>
<td width="50%"><img src="assets/viewer-step-20000.png" alt="Viewer at training step 20000"><br><sub><b>Step 20,000</b>: validation perplexity 13.40</sub></td>
</tr>
</table>

Open [`docs/demo/index.html`](docs/demo/index.html) through any static server
(`python -m http.server -d docs/demo`), or run the live CPU-only API with `make serve`.
The viewer is dependency-free (plain canvas, no CDN, no build step) and supports drag to rotate,
wheel to zoom, hover for residue details, autoplay through checkpoints, and deep links such as
`#1BTL&step=737`.

> **Read the colours as a diagnostic, not as ground truth.** This model is small and undertrained
> (see below). An untrained network also produces a colour pattern, which is exactly why step 1 is shown.

## What is this?

Aminoscope trains small ESM-style protein language models on UniRef50, then asks two honest questions:

1. **How well do they predict the effect of mutations?** Scored on
   [ProteinGym](https://github.com/OATML-Markslab/ProteinGym) against a random-init network and a
   BLOSUM62 baseline, so a number is never reported without something to compare it to.
2. **What did they actually learn?** Linear probes on frozen hidden states, each with a random-init
   and a shuffled-label control, tracked across log-spaced training checkpoints.

## Results so far

Measured on a single RTX 3060 Laptop (6 GB). Full tables and caveats: [docs/RESULTS.md](docs/RESULTS.md).

| Model | Params | Val. perplexity | ProteinGym mean Spearman (217 assays) |
|-------|-------:|----------------:|--------------------------------------:|
| Amino-acid frequencies (no context) | – | 18.04 | – |
| Random init | 7.9M | – | 0.016 |
| **aminoscope-XS**, 20k steps (~0.3B tokens) | 7.9M | **13.40** | 0.034 |
| BLOSUM62 | – | – | **0.202** |
| aminoscope-XS, 60k steps | 7.9M | 🔨 training | 🔨 |
| aminoscope-XS, homologs removed | 7.9M | ⏳ | ⏳ |
| aminoscope-S / M | ~25M / ~85M | ⏳ | ⏳ |

**The first model is undertrained** (about 3% of one epoch of UniRef50). It beats an untrained network
but loses clearly to BLOSUM62, and I report that as it is. The homolog search has run
(375,925 training sequences, 0.95%, are ≥30% identical to a ProteinGym target; 67,356 are ≥50%), but
the comparison needs a retrain that has not finished yet.

## Highlights

- **From scratch, end to end:** tokenizer, sharded data pipeline, rotary-embedding encoder, resumable
  trainer, evaluation harness, probes, API and viewer.
- **Leakage-controlled:** cluster-level validation split, plus MMseqs2 homolog removal at 30% and 50%
  identity with the default hit cap lifted so relatives are not silently truncated.
- **Reproducible by construction:** a run is fixed by a config, a git commit, a seed and SHA-256-hashed
  shards. Resuming refuses a changed schedule, batch size, seed or dataset.
- **Exact resume:** a test asserts that an interrupted-and-resumed run ends with *identical weights* to an
  uninterrupted one, with dropout on.
- **Survives preemption:** atomic, fsync'd checkpoints with rolling retention plus permanent log-spaced
  milestones; a corrupt newest checkpoint falls back to the previous one.
- **Runs anywhere:** CPU, CUDA or Apple MPS; `make smoke` runs the whole pipeline on CPU in seconds.

## How it fits together

```mermaid
flowchart LR
    F[UniRef50 FASTA] --> P[filters + cluster split + tokenizer]
    P --> S[(hashed shards + manifest)]
    PG[ProteinGym targets] --> M[MMseqs2 30% / 50%]
    S --> M --> X[exclude lists]
    S --> D[masked-LM dataset] --> T[resumable trainer] --> C[(checkpoints)]
    X -.-> D
    C --> E[masked-marginal scoring + baselines]
    C --> Pr[probes + controls]
    C --> V[profile service] --> A[CPU API] --> W[3D viewer]
```

Pure logic never touches the network, the cloud or a specific tracker. Storage, searching, metrics and
device selection sit behind small ports. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quick start

```bash
git clone https://github.com/salgue441/aminoscope && cd aminoscope
make setup      # uv sync + pre-commit hooks
make test       # 215 tests; fails under 95% branch coverage
make smoke      # end-to-end CPU run on synthetic data

plm build-data --fasta data/raw/uniref50.fasta.gz --out data/shards/uniref50
plm train      --data data/shards/uniref50 --out runs/xs
plm eval       --run runs/xs --zip data/raw/DMS_ProteinGym_substitutions.zip \
               --reference data/raw/DMS_substitutions.csv
plm probe      --run runs/xs --data data/shards/uniref50
plm find-homologs --data data/shards/uniref50 --reference data/raw/DMS_substitutions.csv \
               --out runs/exclusions --workdir runs/mmseqs
plm train      --data data/shards/uniref50 --out runs/xs-filtered --exclude runs/exclusions/exclude_30.txt
make serve     # CPU-only API + viewer at http://127.0.0.1:8000
make demo      # bake the static showcase into docs/demo
```

Requires [uv](https://docs.astral.sh/uv/) and, for leakage removal, [MMseqs2](https://github.com/soedinglab/MMseqs2).
Datasets live under `data/` and are git-ignored; only manifests are committed, so cloning stays small.

## Engineering practices

- **Test-first.** Every module began with a failing test; 215 tests at 99% branch coverage, enforced at 95%
  by pytest and CI. Property-style tests pin the properties that matter (rotary scores depend only on
  relative offset; padding never changes real positions; resume is bit-exact).
- **Reviewed.** An independent review of the whole branch found real defects (milestone checkpoints that
  were never written, resume accepting a changed config, an assay filter that silently dropped data). Each
  was fixed with a failing test first.
- **SOLID in practice.** Narrow `Protocol` ports (`HomologSearcher`, `MutationScorer`, `MetricsSink`,
  `SequenceStore`), adapters at the edges, a thin CLI over application services.
- **Quality gates.** `ruff` lint and format, pre-commit hooks, and CI running lint, tests and the smoke run.
- **Honest reporting.** Results ship with baselines and controls; limitations are written down, not implied.

## Layout

```
src/plm/        tokenizer, data pipeline, model, trainer, evaluation, probes, API, viewer
configs/        YAML configs: data, model, train, eval
data/manifests/ committed manifests; everything else under data/ is git-ignored
docs/           results, architecture notes, lab log, static demo (docs/demo)
tests/          unit, property and integration tests
```

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 0–3 | Scaffold, data pipeline, encoder, trainer, ProteinGym evaluation | ✅ |
| 4 | Probes with controls | ✅ (composition probes are saturated; see results) |
| 5 | CPU API and 3D viewer with checkpoint slider | ✅ |
| 6 | Longer XS run, homolog-removed retrain, comparison | 🔨 running |
| 7 | S and M scaling, structure-based probes (secondary structure, contacts) | ⬜ |

## Data and credits

- [UniRef50](https://www.uniprot.org/help/uniref) (release 2026_04), © UniProt Consortium, CC BY 4.0.
- [ProteinGym](https://github.com/OATML-Markslab/ProteinGym) v1.3; check its licenses before reuse.
- Viewer example structures (1PGA, 1BTL, 1EMA) are from the [RCSB PDB](https://www.rcsb.org); only C-alpha atoms are bundled.

Predictions are research outputs about mutation effects, **not clinical advice**.
