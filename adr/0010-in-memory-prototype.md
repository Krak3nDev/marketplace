# 0010 — Static-data prototype: in-memory adapters behind the existing ports, added after the database

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 2 asks for the main scenarios to run over the HTTP API on static data first, and then on a database ("API
covers ALL main scenarios, not one GET"). In this project the database integration came first: the code was imported
with PostgreSQL already in place (`ai/00`). The prototype therefore has to be added afterwards, and the history must
not pretend otherwise.

## Decision Drivers
- My answer to the AI's question about the prototype: «In-memory адаптер + честно».
- The ports already exist (repository Protocols, `TransactionManager`, dishka), so a second adapter is the
  cheapest way to show that the application layer does not depend on the database.
- Rewriting the history to put a prototype first is not allowed (DoD: no rewritten history).

## Considered Options
- **In-memory adapters behind the existing ports, selected by `MARKETPLACE_STORAGE=memory`, stated as added after
  the database** — pros: the same commands, routes and error handling run on both storages, and one HTTP test covers
  every scenario without a database. Cons: a second implementation of every repository and read query to keep in
  step. It does not show the order "static first, then database".
- **Only a justified waiver, no code** (the other option I was offered, `ai/08`) — pros: nothing to maintain; DoD §5
  allows not doing a requirement with a reason. Cons: the assignment says a DB schema without an API is not a
  prototype, so the reviewer may not accept a waiver; nothing would show that the application layer runs without a
  database.

## Decision
In-memory adapters (`infrastructure/memory/`), stated openly in `tasks/task2/spec.md` as added after the database.
The following implementation details were chosen by the AI and are reviewed in the PR:
- an APP-scoped `MemoryStore` seeded with static data (`seed.py`: two users, a shop, a category tree, three products);
- a REQUEST-scoped unit of work that hands out private copies and writes back only changed rows on `commit()`, so a
  refused command changes nothing, as a rolled-back transaction would;
- one `asyncio.Lock` held from `lock_by_ids` / `by_id(for_update=True)` until commit, standing in for
  `SELECT … FOR UPDATE`;
- the database's three unique keys (email, one shop per user, transaction id) checked on `commit()`: a lost
  check-then-write race raises `UniqueViolation` and writes nothing, as the unique index does (`9c92b5a`);
- the read side is subclasses of the SQL `*Query` classes, which dishka provides for the same types (`main/di/storage.py`).

## Consequences
- `tests/integration/test_memory_storage.py` runs every main scenario over HTTP with no database: register, log in
  and out, shop, categories, products (create, update, archive, list, filter), checkout, signed webhook, fulfil,
  cancel, my orders and statistics.
- Limits: one process, data lost on restart, one global write lock. It is a demonstration, not a deployment
  mode. Concurrent registrations of one email give one 201 and 409s, as on PostgreSQL
  (`tests/integration/test_unique_races.py`).
- Every new repository method or query needs an in-memory twin. Neither mypy nor dishka catches a missing one,
  because dishka builds the classes at runtime and the Protocol stub silently returns None. Only the memory HTTP test
  catches it, so that test has to cover every route.
