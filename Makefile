.PHONY: setup lint format test cov smoke demo serve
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

# Bake the static showcase from a trained run (default: the first XS run).
RUN ?= runs/xs
demo:
	uv run plm export-viewer --run $(RUN) --model-config configs/model/xs.yaml --out docs/demo

serve:
	uv run plm serve --run $(RUN) --model-config configs/model/xs.yaml
