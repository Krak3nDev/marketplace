# 0020 — Database: an online index on `orders(user_id)` and a pool bounded below `max_connections`

- **Status:** proposed (the student accepts or changes it)
- **Date:** 2026-11-28

## Context
Two database findings of the Task 5 baseline (`docs/evidence/task5/baseline/`, `tasks/task5/audit.md`):
- **Connections.** `create_engine` had `pool_size=20, max_overflow=200`: up to 220 connections per process, while
  PostgreSQL's `max_connections` is 100. When bcrypt stalled the event loop, requests piled up, each holding a
  connection, and PostgreSQL refused the rest (`too many clients`: 63 / 0 / 38 per baseline run, 8 608 at 3× the
  rate) — every refusal a 503 to the client. On Render a blue-green deploy runs two instances at once.
- **`GET /orders/me`.** There is no index on `orders.user_id` (a foreign key; PostgreSQL does not index those by
  itself). The plan reads all 60 000 orders for a buyer's ~12 (`explain.txt`, statement 5: Seq Scan, 718
  buffers, 1.5 ms), and `pg_stat_user_tables` counts ~50 M order rows read per baseline run. Cheap at this volume,
  linear in the table.

## Decision Drivers
- Little's law: ~100 req/s × ~5 ms of holding a connection ≈ 0.5 connections on average; even the slow login
  (a connection held during its ~0.2 s hash) adds < 1. A pool of tens is ample; hundreds only hide a stall.
- The database's limit is shared: the other instance, migrations, `psql`. One process must not be able to take it.
- Index changes go through the online-index deploy step (`adr/0015`: `CREATE INDEX CONCURRENTLY`, not in the
  start-up migrations), so a big `orders` table does not block the start.

## Considered Options
- **Pool 10 + 10 overflow, `pool_timeout=5`** (`infrastructure/persistence/setup.py`). Pros: two instances use at
  most 40 of 100; past 20, a request waits for a connection and then gets a 503 from the pool instead of the
  server refusing new connections to everyone. Cons: under overload the excess waits up to 5 s before its 503.
- **Raise `max_connections`.** Pros: no code change. Cons: every PostgreSQL connection is a process with its own
  memory; on a managed free plan the setting is not ours to change; the stall that piles requests up stays.
- **A pooler (PgBouncer) in front of PostgreSQL.** Pros: many client connections over few server ones. Cons: one
  more service to deploy and watch; not needed when the app itself stays under the limit.
- **Index `ix_orders_user_id` in `ONLINE_INDEXES`.** Pros: an index scan of the buyer's rows; built
  concurrently. Cons: one more index to maintain on every order insert.
- **Rewrite `ListMyOrdersQuery` (filter inside the subquery, `LIMIT`).** Not done: PostgreSQL already pushes the
  `user_id` filter into the scan (the plan filters at the Seq Scan); paging `/orders/me` changes the API.

## Decision
Bound the pool to 10 + 10 with a 5 s timeout, and add `ix_orders_user_id` as an online index.

## Consequences
- After (`docs/evidence/task5/after/`, `3c6e956`): no refused connections, at most 12 in use; the plan of
  `/orders/me` is a Bitmap Index Scan, 1.49 → 0.12 ms (`after/explain.txt`). The index's effect on the latency of
  the whole mix is within the spread — the honest size of this fix at 60 000 orders.
- The bound alone was not enough: at 3× the rate (`after-x3`) no connection was refused, but 84 % of requests timed
  out in the pool while the CPU was a third used — the 20 connections sat idle in transactions (logins during the
  hash, `02569e0`; the identity check holding one connection while asking for a second, a pool deadlock,
  `74d8a32`). After both: 42 % errors at 3×, 204 req/s served, the CPU (99.8 %) is the limit
  (`after-deadlock-fix-x3`).
- Rule that follows: the identity check never holds a connection while it asks for a second, when it is the
  request's first statement (every route asks who is signed in first). A command that reads before asking would
  still nest (`by_id` falls back to the request's connection) — watch it. `tests/integration/test_pool_deadlock.py`
  serves `/orders/me`, the seller statistics, checkout and logout from a pool of one connection.
- Watch: `POOL_SIZE + MAX_OVERFLOW` per instance × instances must stay well under `max_connections`
  (`tests/infrastructure/test_connection_pool.py`); `marketplace create-indexes` must run after this deploy.
