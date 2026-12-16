.PHONY: setup lint format test smoke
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

# End-to-end CPU smoke run; filled in as the pipeline lands (Phase 2).
smoke:
	uv run python -m plm.utils.hardware
