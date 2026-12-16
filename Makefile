.PHONY: setup lint format test cov smoke model-service gateway web demo-data test-all gateway-test gateway-lint web-test web-build
setup:
	uv sync
	uv run pre-commit install

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

test:
	uv run pytest -q

cov:
	uv run pytest -q --cov-report=html

# End-to-end CPU smoke run on synthetic data: build shards, train, probe.
SMOKE_DIR ?= runs/smoke-toy
smoke:
	uv run python -m plm.utils.hardware
	rm -rf $(SMOKE_DIR) && mkdir -p $(SMOKE_DIR)
	uv run python scripts/toy_fasta.py $(SMOKE_DIR)/toy.fasta
	uv run plm build-data --fasta $(SMOKE_DIR)/toy.fasta --out $(SMOKE_DIR)/data --config configs/data/debug.yaml
	uv run plm train --data $(SMOKE_DIR)/data --out $(SMOKE_DIR)/run --device cpu \
		--model-config configs/model/debug.yaml --train-config configs/train/debug.yaml
	uv run plm probe --run $(SMOKE_DIR)/run --data $(SMOKE_DIR)/data --device cpu \
		--model-config configs/model/debug.yaml --n-sequences 20

# --- three-process stack: Python model service, Go gateway, Next.js app -------------------------
RUN ?= runs/xs

model-service:
	uv run plm serve --run $(RUN) --model-config configs/model/xs.yaml --port 8001

gateway:
	cd gateway && MODEL_URL=http://127.0.0.1:8001 RESULTS_PATH=../docs/results.json go run ./cmd/gateway

web:
	cd web && pnpm dev

# Bake every protein x checkpoint into web/public/demo-data.json for the backend-free showcase.
demo-data:
	cd gateway && MODEL_URL=http://127.0.0.1:8001 go run ./cmd/gateway export -out ../web/public/demo-data.json

# 95% merged statement coverage across the gateway, as for the Python package.
gateway-test:
	cd gateway && go vet ./... && go test -race -covermode=atomic -coverpkg=./... -coverprofile=cover.out ./...
	cd gateway && go tool cover -func=cover.out | awk '/^total:/ { gsub("%","",$$3); print "gateway coverage: " $$3 "%"; if ($$3+0 < 95) exit 1 }'

gateway-lint:
	cd gateway && test -z "$$(gofmt -l .)" && golangci-lint run ./...

web-test:
	cd web && pnpm lint && pnpm typecheck && pnpm coverage

web-build:
	cd web && pnpm build && pnpm build:static

test-all: test gateway-test web-test
