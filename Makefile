.PHONY: sync tidy fmt lint typecheck test-unit test-integration hooks smoke gate

sync:
	uv sync

tidy:
	uv run python scripts/tidy.py

fmt:
	uv run ruff format .

lint:
	uv run ruff check .

typecheck:
	uv run pyright

test-unit:
	uv run pytest tests/unit

test-integration:
	uv run pytest tests/integration -m integration

hooks:
	uv run pre-commit run --all-files

smoke:
	uv run --no-dev --frozen python -c "import rpdw; print('prod-import-ok')"

gate: tidy fmt lint typecheck test-unit smoke hooks tidy
