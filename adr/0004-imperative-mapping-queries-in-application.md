# 0004 — Imperative mapping; read queries live in `application`

- **Status:** accepted
- **Date:** 2026-11-28

## Context
CQRS queries need table columns. Entities are plain dataclasses mapped imperatively, columns live in
`infrastructure/persistence/tables`.

## Decision Drivers
- The domain stays free of SQLAlchemy: entities are plain dataclasses (invalid states are guarded by value objects and
  sum types, not by ORM models).
- Modularity: a feature's reads should sit next to its commands, so a change to a feature touches one folder.
- Reads must be typed end to end (`TypedDict` views built by `json_shape`), which needs the table columns.

## Considered Options (asked in ai/02)
- **Declarative `Mapped` models as entities** (like ad-product) — pros: typed columns, a mypy plugin for `json_shape`.
  Cons: the domain depends on SQLAlchemy.
- **Imperative mapping, queries in `infrastructure/queries`** — pros: no layer exception. Cons: reads drift away
  from their feature.
- **Imperative mapping, queries in `application/<feature>/`** — pros: better modularity, vertical slices: a feature's
  reads sit next to its commands. Cons: a query imports table definitions from infrastructure.

## Decision
Chosen: imperative mapping with the read queries in `application/<feature>/`, because it keeps the domain free of
SQLAlchemy and a feature's reads next to its commands (my answer in `ai/02`: «Императивные query в application — для
модульности, вертикальными слоями»).

## Consequences
Rule 9 allows `application → infrastructure.persistence.tables` only for query modules; value objects reach the
database through TypeDecorators, so tables keep plain SQL types.
