# Aminoscope gateway

The public API of Aminoscope, in Go. It owns everything that is not a neural network: routing,
caching, rate limiting, CORS, timeouts, request ids, structured logs, the example structures and the
published results. It calls the private Python model service only for checkpoints and profiles.

```bash
go run ./cmd/gateway                      # serve on :8080
go run ./cmd/gateway export -out ../web/public/demo-data.json   # bake the static showcase
go test -race ./...
```

## API

Contract of record: [`openapi.yaml`](openapi.yaml).

| Route | Purpose |
|-------|---------|
| `GET /api/v1/checkpoints` | Saved checkpoints with validation metrics |
| `GET /api/v1/proteins` | Example proteins |
| `GET /api/v1/proteins/{name}` | C-alpha trace, normalised to the unit sphere |
| `GET /api/v1/proteins/{name}/profile?step=N` | Per-residue constraint at a checkpoint (immutable, cacheable) |
| `GET /api/v1/results` | Published evaluation results |
| `GET /healthz`, `GET /readyz` | Liveness, and readiness (checks the model service) |

Errors share one envelope, `{"error": {"code", "message"}}`, with stable codes such as
`protein_not_found`, `step_not_found`, `model_unavailable` and `rate_limited`.

## Configuration

| Variable | Default | |
|----------|---------|---|
| `GATEWAY_ADDR` | `:8080` | Listen address |
| `MODEL_URL` | `http://127.0.0.1:8001` | Private Python service |
| `RESULTS_PATH` | `../docs/results.json` | Re-read on every request, so updates need no restart |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins |
| `RATE_LIMIT_RPS` / `RATE_LIMIT_BURST` | `20` / `40` | Per client IP |
| `REQUEST_TIMEOUT` | `15s` | Per request, including the upstream call |
| `CHECKPOINT_TTL` | `30s` | Stale list is served if the model service fails |
| `PROFILE_CACHE_SIZE` | `512` | LRU entries; concurrent identical requests share one call |
| `LOG_LEVEL` | `info` | |

## Layout

```
cmd/gateway/            main: signals and exit code only
internal/app            command dispatch (serve, export) and wiring
internal/api            routes and error mapping
internal/contract       the public DTOs, built from domain types
internal/service        caching, de-duplication, stale-on-error
internal/upstream       client for the Python service, with typed errors
internal/protein        PDB C-alpha parsing and the embedded catalogue
internal/results        results.json store
internal/export         bakes the static demo document
internal/httpx          middleware: request id, logging, recover, CORS, security headers, timeout, rate limit
internal/server         graceful shutdown
internal/config         environment parsing
```

Dependencies point inward: `api` knows `service`, `service` knows the `upstream.ModelClient`
interface, and nothing in the domain packages knows HTTP. Every package is tested first, with the
race detector on; merged statement coverage is 97%.
