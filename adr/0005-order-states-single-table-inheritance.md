# 0005 — Order states as a sum type on one table (single-table inheritance)

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Status, payment and delivery were independent fields: "paid without paid_at" could be built in code and stored
(audit `docs/audit/2026-11-28-invalid-states.md`).

## Considered Options (ai/05)
- **Derive the state from one `Order` row** (`order.state(now)`, like `Session`) + CHECKs — pros: smallest change,
  ORM tracks changes. Cons: the row object itself can still be inconsistent in code.
- **One class per state, mapped with `polymorphic_on=status`** — pros: `PaidOrder.transaction_id` is required by type,
  a missing transition is a mypy error. Cons: SQLAlchemy cannot change an object's class (identity map keys on class
  + PK; discussed on the SQLAlchemy list, no built-in way), so a transition is written by `OrderRepository.save`.

## Decision
Single-table inheritance; each state's status is declared once (`STATUS` ClassVar) and `save` derives the row from the
mapping (no hard-coded statuses); DB CHECK constraints as the second line; AST rule 8 checks that every transition is saved.

## Consequences
One extra `save()` per transition (checked by rule 8); `with_polymorphic="*"` avoids lazy loads under asyncio;
old rows were converted by migration `9c3d2f1a7b64` (tested on old data).
