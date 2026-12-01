# 0017 — SQL of the read side lives in `*Query` modules (the read DAO), transactions only behind `TransactionManager`

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 2, "Рівні декомпозиції": «роути знають про HTTP; сервіси — про бізнес-операції й доступи; SQL і транзакції —
лише в репозиторіях/DAO. SQL чи транзакції в роутах — порушення меж.» In this project the read side does not match
that sentence word for word. Each `*Query` class in `application/<module>/` (for example
`application/order/list_my_orders.py`) builds its own `select(...)` from the table definitions. This follows CQRS
(ADR 0002), and ADR 0004 placed these reads next to their feature. A reviewer reading only the folder names sees
SQL in `application`. This ADR records why the boundary still holds and what really deviates from it.

## Decision Drivers
- **Each `*Query` is a DAO for one read model.** Its dependencies are an `AsyncSession`, plus `IdProvider` for
  "my" reads or another query (`CurrentShopQuery` for the seller's statistics). It runs its `SELECT` and returns a
  `TypedDict`. It holds no business rule and writes nothing. In
  CQRS terms it is the read-side data-access object, as repositories are for the write side.
- **Modularity** (ADR 0004): a feature's reads sit in the same folder as its commands.
- **The boundary is checked mechanically**, on every commit (lefthook) and in CI (`tests/architecture/ast_rules.py`):

| What is enforced | Rule |
|---|---|
| In `application/`, only `*Query` modules (and `json_shape`) import SQLAlchemy, and only query-building names (`select`, `func`, …). `insert`, `update`, `delete` and `text` are refused. | 1 |
| A `*Query` module imports no third-party package except SQLAlchemy. | 2 |
| A query may only call `session.scalars(select(<json shape>))` and finish it with `.all()` / `.one*()` / `.first()`. Any other session method (`execute`, `commit`, `flush`, `add`) is a violation, so a query can neither write nor end a transaction. | 3 |
| `*Query.execute()` returns a concrete `TypedDict` (or a list or optional of one). | 4 |
| Every use case class is named `*Command` or `*Query`. A module that defines a `*Command` is not a query module, so it cannot import SQLAlchemy (rule 1). | 7 |
| `presentation/` never imports `infrastructure/`. Of `infrastructure/`, `application/` may import only `infrastructure.persistence.tables`, and only from a `*Query` module. | 9 |
| `presentation/` (the routes), `domain/` and `common/` import neither `sqlalchemy` nor `psycopg`. | 10 |

- **Transactions.** The request's `AsyncSession` is REQUEST-scoped (dishka) and begins its transaction on the first
  statement. Commands end it only through the `TransactionManager` port (`application/common/transaction_manager.py`):
  `commit()` / `flush()`, implemented by `SQLTransactionManager` in `infrastructure/persistence`. Whatever is not
  committed is rolled back when the container closes the session at the end of the request (the `db ROLLBACK` lines
  in `docs/evidence/task2-log-sample.txt`). Routes see neither a session nor SQL. They call a command or a query
  and map its outcome to HTTP.

## Considered Options
- **`*Query` modules in `application/<module>/`, guarded by rules 1–4, 7, 9 and 10** (the current code). Pros:
  reads are typed end to end and sit with their feature. They skip the domain model (ADR 0002). Every boundary in
  the table above fails the commit if it is broken. Cons: SQL text appears in the application layer, which a
  literal reading of the bullet rejects; these modules import table definitions from infrastructure.
- **Queries in `infrastructure/queries` behind a Protocol port per query.** Considered in ADR 0004 (`ai/02`). Pros:
  the bullet is met to the letter, since only infrastructure holds SQL. Cons: one Protocol plus one implementation
  per read, and a feature's reads move away from its folder.
- **Reads through the repositories (no CQRS read side).** This was the imported code (ADR 0002). Cons: read methods
  for screens grow in the repositories, and the results were untyped dicts.

## Decision
Chosen: keep the read side's SQL in the `*Query` modules as the read DAO, with transactions committed only through
`TransactionManager`, because the reads stay with their feature and the AST rules keep SQL out of routes and the domain.

## Consequences
- Rule 10 was added with this decision: no route, entity or common module imports SQLAlchemy or the driver.
What still deviates from «SQL і транзакції — лише в репозиторіях/DAO», stated plainly:
- `*Query` modules hold SQL in `application/` and import `infrastructure.persistence.tables`. They are a DAO by
  role, not by folder.
- `SQLSessionRepository.save_expiry` opens its own short transaction from the pool instead of going through
  `TransactionManager`. The sliding session expiry is stored even if the command later fails. It is a repository,
  but this transaction is not the request's.
- `unique_keys_checked` rolls the request's transaction back when PostgreSQL refuses a unique key. It does this
  inside `SQLTransactionManager` and also inside `SQLOrderRepository.save`, so a repository ends the transaction
  there. PostgreSQL has already aborted that transaction.
- `check_database` (lifespan) runs `SELECT now()` on a raw connection at start-up. That is infrastructure, but
  neither a repository nor a DAO.
- The AST rules check imports and call shapes, not behaviour. A repository method may run any SQL. Only review
  and the integration tests check what it does.
- With `MARKETPLACE_STORAGE=memory`, the in-memory read classes subclass the SQL `*Query` classes (ADR 0010). Their
  SQL is never run there.
