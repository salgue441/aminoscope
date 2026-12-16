# Architecture

```
FASTA ─▶ filters ─▶ cluster split ─▶ tokenizer ─▶ shards + manifest
                                                     │
 ProteinGym targets ─▶ MMseqs2 (30%, 50%) ─▶ exclude_*.txt
                                                     ▼
                         MaskedLMDataset ─▶ Trainer ─▶ checkpoints
                                                     │
                      scorers (model / random / BLOSUM62) ─▶ benchmark table
                      probes (model / random-init / shuffled) ─▶ per-checkpoint scores
```

## Serving and visualisation

```
browser ─▶ Next.js (:3000) ──/api/gateway/*──▶ Go gateway (:8080) ──/internal/*──▶ Python model service (:8001)
              │                                    │                                   │
              └─ static mode: /demo-data.json      ├─ structures (embedded PDB C-alpha) └─ checkpoints, profiles
                                                   ├─ results.json
                                                   └─ cache, rate limit, CORS, timeouts, request ids
```

| Process | Owns | Does not do |
|---------|------|-------------|
| Next.js `web/` | UI, routing, the data-source abstraction (HTTP or static) | Talk to Python; hold business rules |
| Go `gateway/` | The public contract (`openapi.yaml`), caching, limits, structures, results | Run models |
| Python `plm.serving` | What needs PyTorch: list checkpoints, compute a residue profile | Be reachable from the browser; serve files |

`ProfileService` turns a checkpoint into a per-residue constraint score (mean predicted loss over the
19 substitutions, rank-normalised within the protein). Profiles for a `(protein, step)` never change, so the
gateway caches them (LRU, with request de-duplication) and tells clients to cache them for a year.
If the model service is down the gateway serves stale checkpoint lists and answers `503` with a typed
error for the rest, which the UI turns into a retry prompt.

`gateway export` calls the same code path for every protein and checkpoint and writes
`demo-data.json`, so the static site and the live site cannot drift apart.

The web app follows five component levels, each importing only from the ones beneath it:
`components/ui` (shadcn primitives) → `atoms` → `molecules` → `organisms` → `templates` → pages in `app/`.

## Layers

| Layer | Package | Rule |
|-------|---------|------|
| Pure logic | `plm.data`, `plm.model`, `plm.eval` | No network, no tracker, no hard-coded device |
| Ports | `HomologSearcher`, `MutationScorer`, `MetricsSink`, `SequenceStore` | Small `Protocol`s, defined where they are consumed |
| Adapters | `MMseqsSearcher`, `JsonlSink`, `ShardReader` | The only code that touches subprocesses or disk formats |
| Services | `plm.workflows` | Wire components together; no logic of their own beyond wiring |
| Interface | `plm.cli`, `plm.serving.app` | Argument parsing and a thin private HTTP shell |

## Design decisions

- **Determinism.** Item `i` of epoch `e` is a pure function of `(seed, e, i)`, and the epoch
  order is a pure function of `(seed, e)`. A checkpoint therefore only needs `(epoch, position)`
  to resume on the exact data order; a test asserts that interrupted and uninterrupted runs
  end with identical weights.
- **Leakage.** Splits are by UniRef50 cluster id. Homolog removal is a list of ids to exclude
  from training, produced per identity threshold, so the same shards serve every variant.
- **Integrity.** Shards are hashed (SHA-256) in a manifest and verified before training.
- **Atomic checkpoints.** Written to a temp file then renamed; rolling retention plus
  permanent log-spaced milestones for probing emergence.
- **Masked marginals.** Mutations are scored `log p(mut) - log p(wt)` with the site masked;
  multi-mutants sum independent site terms (a documented approximation).

## Quality gates

`ruff` lint and format, `pytest` with a 95% coverage floor (branch coverage), Go vet, `golangci-lint`,
the race detector and a 95% coverage floor, `govulncheck`, ESLint, `tsc`, Vitest coverage thresholds,
both web builds, and an end-to-end CPU smoke run in CI.
