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
checkpoints ─▶ ProfileService ─▶ FastAPI (CPU only)  ─▶ /api/profile, /data.json
                    │
                    └────────────▶ export_site ─▶ docs/demo (static: HTML + JS + data.json)
```

`ProfileService` turns a checkpoint into a per-residue constraint score (mean predicted loss over
the 19 substitutions, rank-normalised within the protein). The viewer is a dependency-free canvas
renderer of the C-alpha trace; the same `data.json` feeds the live server and the static export.

## Layers

| Layer | Package | Rule |
|-------|---------|------|
| Pure logic | `plm.data`, `plm.model`, `plm.eval` | No network, no tracker, no hard-coded device |
| Ports | `HomologSearcher`, `MutationScorer`, `MetricsSink`, `SequenceStore` | Small `Protocol`s, defined where they are consumed |
| Adapters | `MMseqsSearcher`, `JsonlSink`, `ShardReader` | The only code that touches subprocesses or disk formats |
| Services | `plm.workflows` | Wire components together; no logic of their own beyond wiring |
| Interface | `plm.cli` | Argument parsing only |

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

`ruff` lint and format, `pytest` with a 95% coverage floor (branch coverage), and an
end-to-end CPU smoke run in CI.
