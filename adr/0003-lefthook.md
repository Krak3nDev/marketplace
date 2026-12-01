# 0003 — Git hooks with lefthook

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 1: a git hook must block a dirty commit (format, lint, smoke test, build).

## Decision Drivers
- I already use lefthook in another project (`ad-product`); familiar is a valid reason.
- One YAML file, parallel commands, installable through uv (`lefthook` is a dev dependency, `make hooks`).

## Considered Options
- **pre-commit (framework)** — pros: widespread. Cons: its own environments per hook; not what I use elsewhere.
- **lefthook** — pros: as above. Cons: one more binary (installed via uv).

## Decision
Chosen: lefthook `pre-commit`, because I already use it in `ad-product` and it runs every gate from one YAML file.

## Consequences
- The gates it runs (ruff format, ruff check, mypy, architecture rules, smoke test, build) are listed in
  `standards/quality-gates.md`; that it blocks a dirty commit is shown in
  `docs/evidence/task1-hook-blocks-dirty-commit.txt`.
- Every commit pays ~1–2 s; integration tests stay in CI and `make check` (they need Docker).
