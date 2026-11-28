# 0016 — Database for Task 2: PostgreSQL, kept from the imported code

- **Status:** proposed (the student accepts or changes it)
- **Date:** 2026-11-28

## Context
Task 2 asks for an ADR on the choice of database and ORM. ADR 0001 covers the language, FastAPI and the ORM
(SQLAlchemy 2, imperative mapping). It does not cover the database itself.

PostgreSQL was not chosen during this course. It came with the imported code: `psycopg` and `sqlalchemy` are in
`pyproject.toml` from the original repository's first commit (`5c9452d`, 2025-12-13), and `efa825f` (the same day)
added `postgres:16.4-alpine` to `docker-compose.yaml` (the import itself is in `ai/00`). So the Task 2 question is whether to keep it, now that the code
depends on what it offers.

## Decision Drivers
What the code relies on today. Each point can be checked in the repository:
- **Row locks.** `SELECT … FOR UPDATE` in checkout (`SQLProductRepository.lock_by_ids`, ids in one order so two
  carts cannot deadlock) and in webhook, fulfil and cancel (`SQLOrderRepository.by_id(for_update=True)`). Correct
  stock and an idempotent payment webhook depend on these locks.
- **Constraints as a second guard.** CHECK constraints mirror the order sum type (`paid_has_payment`,
  `fulfilled_has_shipment`, `tracking_only_when_fulfilled`, `cancelled_has_time`) and the product rules
  (`price >= 0`, `discount BETWEEN 0 AND 100`, `stock_quantity >= 0`). Three unique constraints (email, one shop
  per user, transaction id) turn a lost check-then-write race into a 409: SQLSTATE 23505 becomes `UniqueViolation`
  (`infrastructure/persistence/transaction_manager.py`, `tests/integration/test_unique_races.py`).
- **Read models in one statement.** `json_build_object` and `json_agg(… ORDER BY …)` (`application/common/json_shape.py`,
  using the PostgreSQL dialect's `aggregate_order_by`) build each list in a single query that returns a `TypedDict`.
  This keeps the read side free of N+1 queries (`tasks/task2/audit.md`). A recursive CTE reads category ancestors.
- **Tests on the same database.** Integration tests run on PostgreSQL 16 in Docker through testcontainers
  (`tests/integration/pg.py`). `make logs-demo` uses the same image as compose.

## Considered Options
- **Keep PostgreSQL 16 with SQLAlchemy 2 (async), psycopg 3 and Alembic.** Pros: everything above already works
  and is tested. Development (compose, on `127.0.0.1:55432`) and tests use the same database. Cons: integration
  tests and `make logs-demo` need Docker, and the full suite takes about a minute or two (52–104 s measured). The read side uses
  PostgreSQL-specific SQL (`json_agg`, `aggregate_order_by`, `FOR UPDATE OF`), so leaving PostgreSQL means
  rewriting `json_shape.py`.
- **SQLite, for tests or for the prototype.** Pros: no server, no Docker, fast; a file or `:memory:`. Cons: it has
  no `SELECT … FOR UPDATE`, only one write lock for the whole database, so tests on it would not exercise the real
  locking. It has weaker types (type affinity; `Numeric` is not exact) and different JSON functions
  (`json_group_array`), so the read models would need a second dialect. Tests would then check a database that
  production does not use.
- **In-memory adapters only.** Pros: no database at all. Cons: they do not persist anything. They run in one
  process, lose their data on restart and use one global write lock. They are used only as the static-data
  prototype (ADR 0010), never as a way to deploy.

## Decision
Keep PostgreSQL 16, with SQLAlchemy 2 (async, psycopg 3) and Alembic migrations. Tests use the same server through
testcontainers, and the in-memory adapters serve only as the prototype. The reason: locking, constraints and the
single-statement read models are already built on PostgreSQL, and no requirement asks to replace it.

## Consequences
- Docker is required for the integration tests and for `make logs-demo`. The local database listens on 55432,
  not on 5432–5434.
- The read side is tied to PostgreSQL (`json_shape.py`). Moving to another database means rewriting it and its
  AST rule 3.
- The constraints are part of the contract. A new check-then-write path needs its unique constraint, a matching
  key in the in-memory unit of work (`infrastructure/memory/store.py`) and a race test.
- Revisit this ADR if the project ever has to run without a database server (for example a single-file demo).
  SQLite would then need its own read models and locking.
