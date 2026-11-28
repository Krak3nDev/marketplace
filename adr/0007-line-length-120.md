# 0007 — ruff line length 120

- **Status:** accepted
- **Date:** 2026-11-28

## Context
`application/common/json_shape.py` must stay byte-identical to my version (lines up to ~120); with 79 columns
`ruff format` would rewrite it.

## Considered Options (ai/02)
- **Exclude that one file from ruff** — cons: an unchecked file.
- **Move the whole repository to 120** — pros: one rule for all files. Cons: a one-off reformat commit.

## Decision
120 for the whole repository (my answer: "Перевести репо на 120"); the reformat is a separate, formatting-only commit.

## Consequences
`json_shape.py` is checked like every other file and stays byte-identical (verified with `cmp` after formatting and a
hooked commit).
