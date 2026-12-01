# Architecture decision records

MADR format (`standards/adr-template.md`). Numbers are never reused.

| ADR | Decision |
|---|---|
| [0001](0001-python-fastapi-sqlalchemy.md) | Python, FastAPI, SQLAlchemy 2, dishka |
| [0002](0002-cqrs-in-code.md) | CQRS in code, one database |
| [0003](0003-lefthook.md) | Git hooks with lefthook |
| [0004](0004-imperative-mapping-queries-in-application.md) | Imperative mapping; read queries in `application` |
| 0005 | withdrawn on review: order states as single-table inheritance — an implementation detail, kept in `ai/05` |
| [0006](0006-errors-as-types.md) | Errors as types: exceptions only for the global handler |
| 0007 | withdrawn on review: line length 120 — a formatting setting, kept in `ai/02` |
| [0008](0008-business-process-id-logging.md) | Business-process id on every log line: asgi-correlation-id (Task 2) |
| [0009](0009-dependency-management.md) | Dependencies: dishka DI, a ContextVar for the business-process id (Task 2) |
| [0010](0010-in-memory-prototype.md) | Static-data prototype: in-memory adapters, added after the database (Task 2) |
| [0011](0011-mutation-testing-mutmut.md) | Mutation testing with mutmut: scope, one shared database (Task 3) |
| [0012](0012-e2e-uvicorn-process-on-migrated-postgres.md) | E2E as a real uvicorn process on a migrated PostgreSQL (Task 3) |
| [0013](0013-ci-github-actions-conventional-commits.md) | CI on GitHub Actions: one job per gate, our own Conventional Commits check (Task 4) |
| [0014](0014-cd-render-staging.md) | Staging on Render: Docker web service + Postgres, deployed after CI passes (Task 4) |
| [0015](0015-migrations-on-start-separate-data-index-seed.md) | Structural migrations on start; data updates, indexes and seed as separate steps (Task 4) |
| [0016](0016-database-postgresql.md) | Database: PostgreSQL, kept from the imported code; SQLite and in-memory weighed (Task 2) |
| [0017](0017-sql-in-query-modules.md) | Read-side SQL in `*Query` modules (the read DAO), transactions only via `TransactionManager` (Task 2) |
| [0018](0018-load-k6-profiler-py-spy.md) | Load and profiling: k6 open model in Docker, py-spy sidecar, pg_stat_statements (Task 5) |
| [0019](0019-password-hashing-library-di.md) | Password hashing extracted into `packages/password-hashing`: Protocols, injected runner (Task 5) |
| [0020](0020-orders-user-index-bounded-pool.md) | Database: online index `orders(user_id)`, pool bounded below `max_connections` (Task 5) |
