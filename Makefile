.PHONY: help hooks arch ruff ruff-fix format mypy test check

UV := uv run

help:
	@echo "Available targets:"
	@echo "  hooks      - install git hooks (lefthook)"
	@echo "  arch       - architecture rules (AST checks for queries)"
	@echo "  ruff       - run ruff lint"
	@echo "  ruff-fix   - run ruff lint with autofix"
	@echo "  format     - format code with ruff"
	@echo "  mypy       - type-check src/ and tests/ with strict mypy"
	@echo "  test       - run pytest"
	@echo "  check      - format check + lint + mypy + pytest"

hooks:
	$(UV) lefthook install

arch:
	$(UV) pytest -q tests/architecture

ruff:
	$(UV) ruff check .

ruff-fix:
	$(UV) ruff check --fix .

format:
	$(UV) ruff format .

mypy:
	$(UV) mypy src tests

test:
	$(UV) pytest

check: format ruff mypy arch test
