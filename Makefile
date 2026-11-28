.PHONY: help hooks arch mutation ruff ruff-fix format format-check mypy test check commits image

UV := uv run

help:
	@echo "Available targets:"
	@echo "  hooks      - install git hooks (lefthook)"
	@echo "  arch       - architecture rules (AST checks for queries)"
	@echo "  mutation   - mutation testing (mutmut) on one PostgreSQL in Docker; results in mutants/"
	@echo "  ruff       - run ruff lint"
	@echo "  ruff-fix   - run ruff lint with autofix"
	@echo "  format     - format code with ruff (rewrites files)"
	@echo "  format-check - check formatting without changing files"
	@echo "  mypy       - type-check src/ and tests/ with strict mypy"
	@echo "  test       - run pytest"
	@echo "  check      - format check + lint + mypy + pytest"
	@echo "  commits    - Conventional Commits check of this branch's commits since BASE (default origin/main)"
	@echo "  image      - docker build of the image staging runs (GIT_SHA = HEAD, shown by /version)"

hooks:
	$(UV) lefthook install

arch:
	$(UV) pytest -q tests/architecture

MUTATION_DB := marketplace-mutation-db
MUTATION_PORT := 55432

mutation:
	docker rm -f $(MUTATION_DB) >/dev/null 2>&1 || true
	docker run -d --name $(MUTATION_DB) -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=marketplace \
		-p $(MUTATION_PORT):5432 postgres:16 >/dev/null
	until docker exec $(MUTATION_DB) pg_isready -U test -d marketplace >/dev/null 2>&1; do sleep 1; done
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
	$(UV) mypy src tests

test:
	$(UV) pytest

check: format-check ruff mypy arch test

BASE ?= origin/main

commits:
	python3 scripts/check_commits.py --range $(BASE)..HEAD

image:
	docker build --build-arg GIT_SHA=$$(git rev-parse HEAD) -t marketplace:local .
