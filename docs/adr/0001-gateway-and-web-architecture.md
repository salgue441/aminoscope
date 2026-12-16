# ADR 0001: Go gateway, Python model service, Next.js app

Status: accepted

## Context

The first viewer was a static page plus a FastAPI app that did everything: serve files, parse
structures, cache, and run the model. Only the last job needs Python (PyTorch). The project is meant
to be shown, so it needs a proper UI and an API with production concerns (limits, caching, timeouts).

## Decision

```
browser ─▶ Next.js (web/) ──rewrite──▶ Go gateway (gateway/) ──HTTP──▶ Python model service (plm/serving)
                                         │
                                         ├─ structures (PDB C-alpha parsing, embedded examples)
                                         ├─ results (JSON file)
                                         └─ caches, rate limit, CORS, timeouts, request ids, logs
```

- **Go is the API gateway and main API.** Public contract: `/api/v1/*`, specified in
  `gateway/openapi.yaml`. It owns everything that is not model inference.
- **Python keeps only inference**: list checkpoints and compute a per-residue profile. Exposed on a
  private port under `/internal/*`, never to the browser. It is the single source of truth for what a
  checkpoint is, so the gateway does not know checkpoint file names.
- **Next.js (App Router, no `src/` directory, TypeScript, shadcn/ui)** is the UI. Components follow
  Atomic Design, five levels: atoms, molecules, organisms, templates, pages (`app/`). shadcn
  primitives in `components/ui` are the foundation under the atoms.
- **Static showcase mode.** `gateway export` bakes every protein x checkpoint into
  `web/public/demo-data.json`; the same UI can then be built without any backend.

## Consequences

- Three processes to run locally (`make dev`), in exchange for clear boundaries and a UI that can
  be deployed without Python.
- The structure parser exists once, in Go, with its own tests. The Python copy was removed.
- Model-service failures surface as 503 from the gateway; cached profiles keep working.
