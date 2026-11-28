# 01 — Stack: uv + ruff + strict mypy

## My prompt (verbatim)
> по стеку мне нужен uv, ruff, strict mypy. [...] плюс код я буду ревьювить. давай будем идти по тихоньку и сначлаа мигрируем то что есть + начнем выполнения 1 задания

## What "strict" means here (acceptance criteria)
- `mypy --strict` over `src/` **and** `tests/`, no global escape hatches
  (`disable_error_code`, `ignore_missing_imports`, `disallow_subclassing_any = false` removed).
- Only per-module exception: `testcontainers.*` (ships without type hints).
- No bare `# type: ignore` — every ignore must name its error code.
- ruff `exclude` applies to lint (it was misplaced under `[tool.ruff.format]`
  and excluded `tests/`).
- CI and Makefile type-check `src tests`; `make check` is green.
