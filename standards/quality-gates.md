# Quality gates

Every gate runs on every commit that touches the files it checks (lefthook `pre-commit`, `make hooks` once per clone:
format, lint, types and architecture run when Python files are staged; smoke and build on every commit) and in **CI**
on every pull request, where all of them always run. A red gate blocks the commit / the merge; skipping hooks (`--no-verify`, `LEFTHOOK=0`) is not allowed.

| Gate | Command | Blocks |
|---|---|---|
| Format | `uv run ruff format --check` | unformatted code (line length 120) |
| Lint | `uv run ruff check` | lint errors, unused imports, import order |
| Types | `uv run mypy src tests` | anything strict mypy rejects, explicit `Any`, untyped imports (`disallow_any_explicit/decorated/unimported`), `# type: ignore` without a code |
| Architecture | `uv run pytest tests/architecture` (`make arch`) | the AST rules below |
| Smoke | `uv run pytest tests/test_smoke.py` | the app not assembling or an endpoint not routed |
| Build | `uv build` | a package that does not build |
| Tests (CI, `make check`) | `uv run pytest` | unit, integration (PostgreSQL in Docker), migration (`alembic upgrade head` + `alembic check`), data-change trace |

## Architecture rules (`tests/architecture/ast_rules.py`)
1. SQLAlchemy in `application` only inside query modules, only query-building names.
2. A query module imports no third-party package but SQLAlchemy.
3. Reads only via `session.scalars(select(<json shape>))` + `.all()` / `.one*()`.
4. `*Query.execute()` returns a `TypedDict` (or `list` / `Optional` of one).
5. No `pydantic` anywhere.
6. `HTTPException` only in `presentation/` and `main/`.
7. Every use case is `*Command` / `*Query`; input is one keyword-only frozen `*Request` (or none); a Command returns frozen dataclass(es).
8. An order transition's result reaches `save()` / `add()`.
9. Dependencies point inwards (domain → common; infrastructure / presentation never import each other or `main`).
10. No SQLAlchemy or psycopg in `presentation/`, `domain/`, `common/` (ADR 0017).

Each rule has a test with a good example and mutated bad ones, so a rule that silently stops working fails too.
