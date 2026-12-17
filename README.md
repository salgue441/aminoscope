<div align="center">

# 🔬 aminoscope

**Protein language models trained from scratch: leakage-controlled evaluation, honest baselines, and a web app that shows what the model learns as it trains.**

![Python](https://img.shields.io/badge/python-3.12-3776ab?logo=python&logoColor=white)
![Go](https://img.shields.io/badge/go-1.27-00add8?logo=go&logoColor=white)
![Next.js](https://img.shields.io/badge/next.js-16-000000?logo=nextdotjs&logoColor=white)
![Tests](https://img.shields.io/badge/tests-391%20passing-2ea44f)
![Coverage](https://img.shields.io/badge/coverage-python%2099%25%20%C2%B7%20go%2097%25%20%C2%B7%20web%2099%25-2ea44f)

<img src="assets/chain.svg" alt="Animated protein chain coloured from N to C terminus" width="100%">

<sub>Illustration only: a stylised residue chain, coloured N → C terminus.</sub>

</div>

---

## Watch a model learn

Step through training and every residue of a real structure is restained by how strongly the model
resists changing it, like a histology slide: pale eosin for flexible positions, deep hematoxylin for
constrained ones. Drag to rotate, scroll to zoom, hover for a residue, press play to run through the
checkpoints. Structure shown: TEM-1 β-lactamase (PDB 1BTL).

<img src="assets/app-viewer.png" alt="The viewer: protein picker, checkpoint slider and colour legend beside a circular eyepiece showing 1BTL" width="100%">

<table>
<tr>
<td width="50%"><img src="assets/app-results.png" alt="The results page: dataset counts and the model comparison table"></td>
<td width="50%" valign="top">

**Results page.** Dataset counts and every model next to its baselines, with status badges for runs
that are still training. It reads the same `results.json` the gateway serves.

**Two ways to run it.** Live, against the Go gateway and the Python model service, or as a static
site built from a baked `demo-data.json` with no backend at all.

</td>
</tr>
</table>

> **Read the colours as a diagnostic, not as ground truth.** This model is small and undertrained
> (see below). An untrained network also produces a colour pattern, which is exactly why the first
> checkpoint is there to compare against.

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
| **aminoscope-XS**, 60k steps (~1.0B tokens) | 7.9M | **12.86** | 0.046 |
| **aminoscope-XS**, 60k steps, homologs removed | 7.9M | **12.77** | 0.054 |
| aminoscope-S / M | ~25M / ~85M | ⏳ | ⏳ |

**All three models are undertrained** (the 60k-step runs saw about 10% of one epoch of UniRef50).
They beat an untrained network but lose clearly to BLOSUM62 (0.202), and I report that as it is.
Tripling the training moved Spearman from 0.034 to 0.046. Removing the 375,925 training sequences
(0.95%) that are at least 30% identical to a ProteinGym target did **not** lower the score
(0.054 against 0.046), so at this scale there is no sign that homologs were helping. With one seed
and a gap this small, I read that as "no measurable leakage effect", not as "removal helps".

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
- **Right tool per layer:** a Next.js app for the UI, a Go gateway for the public API, and Python only
  where PyTorch is needed. The model service is private and never exposed to the browser.

## How it fits together

```mermaid
flowchart LR
    subgraph training [Python: training and evaluation]
        F[UniRef50 FASTA] --> P[filters + cluster split + tokenizer]
        P --> S[(hashed shards)]
        S --> T[resumable trainer] --> C[(checkpoints)]
        PG[ProteinGym] --> M[MMseqs2 30% / 50%] --> X[exclude lists]
        S --> M
        X -.-> T
        C --> E[scoring, baselines, probes]
    end
    subgraph serving [Serving]
        C --> MS[model service :8001 private]
        MS --> GW[Go gateway :8080]
        GW --> W[Next.js app :3000]
    end
    B((browser)) --> W
```

The browser only ever talks to Next.js, which forwards `/api/gateway/*` to the **Go gateway**. The
gateway owns routing, caching, rate limiting, CORS, timeouts, structures and results, and calls the
**Python model service** only to list checkpoints and compute per-residue profiles. Why it is split
this way is written up in [ADR 0001](docs/adr/0001-gateway-and-web-architecture.md); the API is
described in [`gateway/openapi.yaml`](gateway/openapi.yaml).

## Quick start

```bash
git clone https://github.com/salgue441/aminoscope && cd aminoscope
make setup       # uv sync + pre-commit hooks
make test-all    # Python (204), Go (97) and web (90) suites with their coverage gates
make smoke       # end-to-end CPU run on synthetic data
```

**Run the app** (three terminals; needs a trained run, e.g. `runs/xs`):

```bash
make model-service RUN=runs/xs   # private Python service on 127.0.0.1:8001
make gateway                     # Go gateway on :8080
make web                         # Next.js on http://localhost:3000
```

or with containers: `RUN_DIR=./runs/xs docker compose up --build`.

**No model, no backend:** `make demo-data` bakes every protein at every checkpoint into
`web/public/demo-data.json`, and `cd web && pnpm build:static` produces a site you can host anywhere.

**Train and evaluate**

```bash
plm build-data --fasta data/raw/uniref50.fasta.gz --out data/shards/uniref50
plm train      --data data/shards/uniref50 --out runs/xs
plm eval       --run runs/xs --zip data/raw/DMS_ProteinGym_substitutions.zip \
               --reference data/raw/DMS_substitutions.csv
plm probe      --run runs/xs --data data/shards/uniref50
plm find-homologs --data data/shards/uniref50 --reference data/raw/DMS_substitutions.csv \
               --out runs/exclusions --workdir runs/mmseqs
plm train      --data data/shards/uniref50 --out runs/xs-filtered --exclude runs/exclusions/exclude_30.txt
```

Requires [uv](https://docs.astral.sh/uv/), Go 1.27+ and Node 24 with pnpm, and for leakage removal
[MMseqs2](https://github.com/soedinglab/MMseqs2). Datasets live under `data/` and are git-ignored;
only manifests are committed, so cloning stays small.

## Engineering practices

- **Test-first, in three languages.** Every module began with a failing test. Coverage is enforced in CI:
  Python 95% branch (99% today), Go 95% statements with the race detector (97%), web thresholds on `lib`,
  `hooks` and the four component levels (99% lines). Property-style tests pin the properties that matter (rotary scores depend only on
  relative offset; padding never changes real positions; resume is bit-exact).
- **Reviewed.** An independent review of the whole branch found real defects (milestone checkpoints that
  were never written, resume accepting a changed config, an assay filter that silently dropped data). Each
  was fixed with a failing test first.
- **SOLID in practice.** Narrow `Protocol` ports (`HomologSearcher`, `MutationScorer`, `MetricsSink`,
  `SequenceStore`), adapters at the edges, a thin CLI over application services.
- **Quality gates.** `ruff`, `gofmt`, `golangci-lint`, `govulncheck`, ESLint and `tsc`; pre-commit hooks; CI runs
  one job per stack plus the CPU smoke run and both web builds.
- **Components by level.** The web app follows Atomic Design: atoms, molecules, organisms, templates and
  pages, on top of shadcn/ui. Each level only imports from the levels below it ([web/README.md](web/README.md)).
- **Honest reporting.** Results ship with baselines and controls; limitations are written down, not implied.

## Layout

```
src/plm/        Python: tokenizer, data pipeline, model, trainer, evaluation, probes, serving (private service)
gateway/        Go: public API, caching, rate limiting, structures, results, static-data export
web/            Next.js (App Router, no src/): components/{ui,atoms,molecules,organisms,templates}, app/ pages
configs/        YAML configs: data, model, train, eval
data/manifests/ committed manifests; everything else under data/ is git-ignored
docs/           results, architecture notes, lab log, ADRs
tests/          Python unit, property and integration tests (Go and web tests sit beside their code)
```

## Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 0–3 | Scaffold, data pipeline, encoder, trainer, ProteinGym evaluation | ✅ |
| 4 | Probes with controls | ✅ (composition probes are saturated; see results) |
| 5 | 3D viewer with checkpoint slider | ✅ |
| 5b | Next.js app, Go API gateway, Python reduced to the model service | ✅ |
| 6 | Longer XS run, homolog-removed retrain, comparison | 🔨 running |
| 7 | S and M scaling, structure-based probes (secondary structure, contacts) | ⬜ |

## Data and credits

- [UniRef50](https://www.uniprot.org/help/uniref) (release 2026_04), © UniProt Consortium, CC BY 4.0.
- [ProteinGym](https://github.com/OATML-Markslab/ProteinGym) v1.3; check its licenses before reuse.
- Example structures (1PGA, 1BTL, 1EMA) are from the [RCSB PDB](https://www.rcsb.org); only C-alpha atoms are bundled in the gateway.

Predictions are research outputs about mutation effects, **not clinical advice**.
