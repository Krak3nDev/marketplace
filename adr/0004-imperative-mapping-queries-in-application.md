# 0004 — Imperative mapping; read queries live in `application`

- **Status:** accepted
- **Date:** 2026-11-28

## Context
CQRS queries need table columns. Entities are plain dataclasses mapped imperatively, columns live in
`infrastructure/persistence/tables`.

## Considered Options (asked in ai/02)
- **Declarative `Mapped` models as entities** (like ad-product) — pros: typed columns, a mypy plugin for `json_shape`.
  Cons: the domain depends on SQLAlchemy.
- **Imperative mapping, queries in `infrastructure/queries`** — pros: no layer exception. Cons: reads drift away
  from their feature.
- **Imperative mapping, queries in `application/<feature>/`** — pros: better modularity, vertical slices: a feature's
  reads sit next to its commands. Cons: a query imports table definitions from infrastructure.

## Decision
My answer: "Императивный query в application — для лучшей модульности. Грубо говоря, вертикальные слои."

## Consequences
Rule 9 allows `application → infrastructure.persistence.tables` only for query modules; value objects reach the
database through TypeDecorators, so tables keep plain SQL types.
