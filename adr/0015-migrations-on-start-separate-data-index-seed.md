# 0015 — Structural migrations on container start; data updates, indexes and seed as separate steps

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 4 («Межі доступу CI», «Міграції без простою»): migrations run inside the image when the container starts, the
same way on staging and prod; structural (blocking) migrations and data updates (non-blocking) are separate steps;
seed is separate from migrations; index creation is a separate step (on a big database up to an hour; inside
start-up migrations with a timeout it loops "timeout → crash → restart"); blue-green: no traffic until ready.
Render's start command has 15 minutes, and `/api/ready` decides when traffic switches (`adr/0014`).

## Decision Drivers
- The assignment's rules above (they are requirements, not choices).
- The free plan has no `preDeployCommand`, Shell or one-off jobs.
- During the switch the old version runs against the already migrated schema.
- No history rewrite: the three old migrations with `UPDATE`s (`b4e8a1c9d2f3`, `5b1e0c7d2a91`, `9c3d2f1a7b64`) and the
  two `create_index` calls have already run.

## Considered Options
Where structural migrations run:
- **From the CI runner** (a job with the database URL) — pros: the migration log sits next to the tests. Cons:
  forbidden by the assignment — the runner must not reach the staging/prod database; it would hold its password.
- **Render `preDeployCommand`** — pros: runs once per deploy, before the new instance. Cons: paid plans only.
- **`marketplace start` in the image** (`alembic upgrade head`, then uvicorn) — pros: the same image does it on every
  platform; a failed migration fails the start, so the old version keeps the traffic. Cons: every start pays the
  check (a fraction of a second at head); two instances starting together must not both migrate →
  `pg_advisory_xact_lock`; a DDL stuck behind a lock would queue all queries → `lock_timeout 5s`.

Indexes:
- **In an Alembic migration** (`autocommit_block` + `CONCURRENTLY`) — pros: versioned with the schema. Cons: still
  runs on start, inside the 15-minute window — the loop the assignment warns about.
- **`marketplace create-indexes`** — `CREATE INDEX CONCURRENTLY` in autocommit, INVALID leftovers rebuilt, not in
  the table metadata (`alembic check` ignores them via `include_object`). Cons: run by hand after a deploy; until
  then queries work, only slower.

Data updates:
- **Inside the structural migration** (as before) — pros: one step, the data is ready together with the schema.
  Cons: one transaction holds the row locks for the whole update, and the start waits for it.
- **`marketplace update-data`**: batches of 1000 rows, one short transaction each, idempotent — pros: a writer waits
  at most one batch; it can run while the new version serves. Cons: the schema must accept both old and new data
  until it has run (expand → backfill → contract); one more manual step. The list is empty now (nothing needs a
  backfill).

Readiness while migrating:
- **Ready only at exactly this version's head** — pros: strict, a version never serves a schema it was not built
  for. Cons: the old instance turns 503 as soon as the new one migrates; Render would stop routing to it before the
  new one is ready — downtime during every deploy with a migration.
- **Ready at head or when the database is ahead** (an unknown, newer revision); 503 when behind or unreachable —
  pros: the old instance keeps serving through the switch, and a rollback or a restarted old instance starts
  (`marketplace migrate` skips the upgrade when the database is ahead). Cons: correct only if every migration is
  compatible with the previous version of the code — a rule kept by review, not checked by a tool.

## Decision
Chosen: structural migrations in `marketplace start` (the image's CMD) and `update-data`, `create-indexes`, `seed` as
separate commands of the same image, because the same start then works on every platform without CI reaching the
database, and long work never runs inside the start-up window.

## Consequences
- `/api/ready` is the health check: ready at head or when the database is ahead, 503 when behind or unreachable.
- Every structural migration must work with the previous version of the code: add columns nullable/with a default,
  backfill with `update-data`, add NOT NULL / drop old columns in a later release (expand → backfill → contract).
- A migration that cannot get its lock within 5 s fails the deploy; it is retried, not forced.
- A rollback (Render: redeploy an older commit) does not downgrade the schema: the older image sees the database
  ahead, skips the upgrade with a warning and serves. A downgrade, if ever needed, is a new forward migration.
- After a deploy that adds an online index or a data update, someone runs the command (`docs/deploy.md`).
- `ix_sessions_user_id` and `ix_order_items_seller_id` were created inside old migrations; they stay there.
