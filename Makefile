.PHONY: help hooks arch ruff ruff-fix format format-check mypy test check

UV := uv run

help:
	@echo "Available targets:"
	@echo "  hooks      - install git hooks (lefthook)"
	@echo "  arch       - architecture rules (AST checks for queries)"
	@echo "  ruff       - run ruff lint"
	@echo "  ruff-fix   - run ruff lint with autofix"
	@echo "  format     - format code with ruff (rewrites files)"
	@echo "  format-check - check formatting without changing files"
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

format-check:
	$(UV) ruff format --check .

mypy:
	$(UV) mypy src tests

test:
	$(UV) pytest

check: format-check ruff mypy arch test
