# 01 — Stack: uv + ruff + strict mypy

## My prompt (spelling corrected)
> По стеку мне нужны uv, ruff, strict mypy. [...] Плюс код я буду ревьюить. Давай будем идти потихоньку: сначала мигрируем то, что есть, и начнём выполнение первого задания.

## What "strict" means here (acceptance criteria)
- `mypy --strict` over `src/` **and** `tests/`, no global escape hatches
  (`disable_error_code`, `ignore_missing_imports`, `disallow_subclassing_any = false` removed).
- Only per-module exception: `testcontainers.*` (ships without type hints).
- No bare `# type: ignore` — every ignore must name its error code.
- ruff `exclude` applies to lint (it was misplaced under `[tool.ruff.format]`
  and excluded `tests/`).
- CI and Makefile type-check `src tests`; `make check` is green.
