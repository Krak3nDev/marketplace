.PHONY: help hooks arch e2e coverage mutation ruff ruff-fix format format-check mypy test check db-up run run-memory logs-demo commits image staging-smoke \
	load-up load-data load profile explain load-down

UV := uv run
LOG_CONFIG := src/marketplace/main/logging.json
PORT ?= 8000
SERVE := uvicorn marketplace.main.web_entrypoint:main --factory --reload --port $(PORT) --log-config $(LOG_CONFIG)

help:
	@echo "Available targets:"
	@echo "  hooks      - install git hooks (lefthook)"
	@echo "  arch       - architecture rules (AST checks for queries)"
	@echo "  e2e        - end-to-end: the service as a separate process on a migrated PostgreSQL, over real HTTP"
	@echo "  coverage   - all tests with line + branch coverage; report in docs/evidence/coverage.txt and htmlcov/"
	@echo "  mutation   - mutation testing (mutmut) on one PostgreSQL in Docker; results in mutants/"
	@echo "  ruff       - run ruff lint"
	@echo "  ruff-fix   - run ruff lint with autofix"
	@echo "  format     - format code with ruff (rewrites files)"
	@echo "  format-check - check formatting without changing files"
	@echo "  mypy       - type-check src/ and tests/ with strict mypy"
	@echo "  test       - all tests: unit, integration and e2e (Docker: PostgreSQL, migrations, the service)"
	@echo "  check      - format check + lint + mypy + pytest"
	@echo "  commits    - Conventional Commits check of this branch's commits since BASE (default origin/main)"
	@echo "  image      - docker build of the image staging runs (GIT_SHA = HEAD, shown by /version)"
	@echo "  db-up      - PostgreSQL in Docker on 127.0.0.1:55432 (POSTGRES_HOST_PORT; not 5432-5434)"
	@echo "  run        - the API on PostgreSQL (POSTGRES_* from the environment), uvicorn with logging.json,"
	@echo "               autoreload, on 127.0.0.1:PORT (default 8000, e.g. make run PORT=8010)"
	@echo "  run-memory - the static-data prototype: no database (MARKETPLACE_STORAGE=memory)"
	@echo "  logs-demo  - real server + throwaway DB + requests -> docs/evidence/task2-log-sample.txt"
	@echo "  load-up    - Task 5: image at HEAD + PostgreSQL in Docker (t5-*), migrate, create-indexes, dataset, API"
	@echo "  load-data  - Task 5: a fresh database with perf/dataset.sql (the load-test data generator)"
	@echo "  load       - Task 5: k6 scenarios RUNS times (default 3) -> docs/evidence/task5/LABEL/summary.md"
	@echo "  profile    - Task 5: one k6 run with py-spy on the API process -> profile.md, flamegraph.svg"
	@echo "  explain    - Task 5: EXPLAIN (ANALYZE, BUFFERS) of the hot queries, row counts, indexes"
	@echo "  load-down  - Task 5: remove the t5-* containers and network"

hooks:
	$(UV) lefthook install

arch:
	$(UV) pytest -q tests/architecture

e2e:
	$(UV) pytest -m e2e

coverage:
	$(UV) pytest -q --cov=marketplace --cov-branch --cov-report=html
	mkdir -p docs/evidence
	$(UV) coverage report | tee docs/evidence/coverage.txt
	@for layer in domain application; do \
		echo "$$layer (lines + branches): $$($(UV) coverage report --include="src/marketplace/$$layer/*" --format=total)%"; \
	done | tee -a docs/evidence/coverage.txt

MUTATION_DB ?= marketplace-mutation-db
MUTATION_PORT ?= 55432
MUTATION_ENV := POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=$(MUTATION_PORT) POSTGRES_USER=test POSTGRES_PASSWORD=test \
	POSTGRES_DB=marketplace

mutation:
	docker rm -f $(MUTATION_DB) >/dev/null 2>&1 || true
	docker run -d --name $(MUTATION_DB) -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=marketplace \
		-p $(MUTATION_PORT):5432 postgres:16 >/dev/null
	until docker exec $(MUTATION_DB) pg_isready -h 127.0.0.1 -U test -d marketplace >/dev/null 2>&1; do sleep 1; done
	$(MUTATION_ENV) $(UV) alembic upgrade head
	rm -rf mutants
	MARKETPLACE_TEST_DB=127.0.0.1:$(MUTATION_PORT) $(UV) mutmut run; status=$$?; \
		docker rm -f $(MUTATION_DB) >/dev/null; mkdir -p docs/evidence; $(UV) mutmut results > docs/evidence/mutation-survivors.txt; exit $$status

ruff:
	$(UV) ruff check .

ruff-fix:
	$(UV) ruff check --fix .

format:
	$(UV) ruff format .

format-check:
	$(UV) ruff format --check .

mypy:
	$(UV) mypy src tests perf packages

test:
	$(UV) pytest

check: format-check ruff mypy arch test

BASE ?= origin/main

commits:
	python3 scripts/check_commits.py --range $(BASE)..HEAD

image:
	docker build --build-arg GIT_SHA=$$(git rev-parse HEAD) -t marketplace:local .

db-up:
	docker compose up -d database

run:
	$(UV) $(SERVE)

run-memory:
	MARKETPLACE_STORAGE=memory PAYMENT_WEBHOOK_SECRET=$${PAYMENT_WEBHOOK_SECRET:-memory-demo-secret} \
		$(UV) $(SERVE)

logs-demo:
	$(UV) python scripts/logs_demo.py

# Task 5: load and profiling on the running image (perf/run.py, adr/0018). LABEL names the results folder
# (default sha-<HEAD>); SCENARIOS runs a subset of perf/load.js; RATE_SCALE multiplies every scenario's rate;
# API_ENV="NAME=value ..." adds settings to the API container (e.g. API_ENV=PASSWORD_HASHING_THREADS=1).
LOAD := $(UV) python perf/run.py
RUNS ?= 3
RATE_SCALE ?= 1
LOAD_ARGS = $(if $(LABEL),--label $(LABEL)) $(if $(SCENARIOS),--scenarios $(SCENARIOS)) --rate-scale $(RATE_SCALE)

load-up:
	$(LOAD) up

load-data:
	$(LOAD) data

load:
	$(LOAD) load --runs $(RUNS) $(LOAD_ARGS) $(if $(STRICT),--strict)

profile:
	$(LOAD) profile $(LOAD_ARGS)

explain:
	$(LOAD) explain $(if $(LABEL),--label $(LABEL))

load-down:
	$(LOAD) down

staging-smoke:
	$(UV) python scripts/staging_smoke.py
