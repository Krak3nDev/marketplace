.PHONY: help hooks arch ruff ruff-fix format format-check mypy test check db-up run run-memory logs-demo

UV := uv run
LOG_CONFIG := src/marketplace/main/logging.json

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
	@echo "  db-up      - PostgreSQL in Docker on 127.0.0.1:55432 (POSTGRES_HOST_PORT; not 5432-5434)"
	@echo "  run        - the API on PostgreSQL (.env), uvicorn with logging.json, autoreload"
	@echo "  run-memory - the static-data prototype: no database (MARKETPLACE_STORAGE=memory)"
	@echo "  logs-demo  - real server + throwaway DB + requests -> docs/evidence/task2-log-sample.txt"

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

db-up:
	docker compose up -d database

run:
	$(UV) uvicorn marketplace.main.web_entrypoint:main --factory --reload --log-config $(LOG_CONFIG)

run-memory:
	MARKETPLACE_STORAGE=memory PAYMENT_WEBHOOK_SECRET=$${PAYMENT_WEBHOOK_SECRET:-memory-demo-secret} \
		$(UV) uvicorn marketplace.main.web_entrypoint:main --factory --reload --log-config $(LOG_CONFIG)

logs-demo:
	$(UV) python scripts/logs_demo.py
