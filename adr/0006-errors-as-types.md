# 0006 — Expected outcomes as types, exceptions only for the global handler

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Every expected outcome was a raised `DomainError` told apart by message; some infrastructure errors fell through to 500.

## Decision Drivers
The pattern I use in `ad-product`: two kinds of errors — exceptions caught by the exception handler, and expected
outcomes handled with `match` in the business logic; sum types where needed.

## Considered Options
- **Exceptions for everything** (the imported code) — pros: no change needed, less code at call sites. Cons:
  invisible in signatures, one 409 for different cases.
- **Result-type library** — not considered in depth; frozen dataclass unions + `match` + `assert_never` need no library.
- **Unions of frozen dataclasses + `AppException(code)` for the global handler** — pros: every expected outcome is
  in the signature, mypy checks each is handled; one handler for the unexpected. Cons: more types, a `match` per
  endpoint.

## Decision
Chosen: unions of frozen dataclasses for expected outcomes and `AppException(code)` only for the global handler,
because every expected outcome is then in the signature and mypy checks that each one is handled.

## Consequences
- Commands return `Outcome1 | Outcome2 | …`; presentation matches them, and `assert_never` makes a new outcome without
  a branch a type error. `AppException` subclasses map by MRO to 401/403/404/409/422/502, anything else is a logged
  500 (503 when the database cannot be reached, ADR 0008); every error is `application/problem+json` with an `ErrorCode`.
- Checkout still raises the legacy `DomainError` for expected failures; converting it removes the legacy classes.
