# 0002 — CQRS at the code level (no separate databases, no event sourcing)

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Reads (order lists, stats, catalog) and writes (checkout, payment, fulfilment) have different needs; services that
do both mix display concerns into the domain.

## Decision Drivers (my reasons)
- **Separation of responsibility** and **explicitness**: a `*Command` changes state, a `*Query` reads; nothing does both.
- **Reading is better**: a query works on the data schema directly (`json_object` → `TypedDict`), bypassing the
  domain model and the ORM, so it is easier to write and to optimize.
- **Easy for an agent (LLM) to work with**: I can write down rules for the layers — what goes where, what a query may
  import, what a command returns — and enforce them (AST rules 1–4, 7, 9), so generated code lands in the right place.
- From the summary of Greg Young's "CQRS Documents" I pasted (the summary itself was AI-generated, the source is
  https://cqrs.wordpress.com/wp-content/uploads/2010/11/cqrs_documents.pdf): a cleaner domain model (repositories
  reduce to get-by-id, aggregates are shaped by behaviour, not by screens), explicit non-functional differences between
  reads and writes, lower cognitive load, a task-based contract (`ConfirmPayment`, `ArchiveProduct` instead of generic
  "edit"), and low or zero cost — the same work, organized differently.

## Considered Options
- **One service class per feature with read and write methods** (the imported code) — pros: familiar. Cons: read
  methods leak into entities and repositories; `dict[str, object]` results; no place to enforce rules.
- **Logical CQRS in code** — pros: as above. Cons: two shapes of code to learn; queries in `application` import
  table definitions (ADR 0004).
- **Physical CQRS (separate read store, events)** — cons: infrastructure and consistency cost with no need at this scale.

## Decision
Chosen: logical CQRS in code — writes are `*Command` over domain entities and repositories, reads are `*Query`
returning a `TypedDict` built with `json_object` / `json_list` — because it separates reads from writes explicitly and
makes the layer rules checkable on every commit.

## Consequences
- Repositories keep only what commands need (lookups and locks for a write, e.g. `by_id`, `by_email`, `lock_by_ids`,
  `by_transaction_id`, plus `add` / `save` / `remove`); every read model is a typed view.
- The rules are checked on every commit; the read side can be cached or moved later without touching commands.
