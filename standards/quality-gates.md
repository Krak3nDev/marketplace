# Quality gates

Format, lint, types and architecture run on every commit that stages Python files; smoke, build and the commit
message on every commit (lefthook `pre-commit` / `commit-msg`, `make hooks` once per clone). **Every** gate always runs
in **CI** (`.github/workflows/code-quality.yaml`) on every pull request and every push to `main`. A red gate blocks the
commit / the merge; skipping hooks (`--no-verify`, `LEFTHOOK=0`) is not allowed. Each CI job has a stable name: that
name is the required status check on `main`.

| Gate | CI job | Command | Blocks |
|---|---|---|---|
| Format | `Format` | `uv run ruff format --check` | unformatted code (line length 120) |
| Lint | `Lint` | `uv run ruff check` | lint errors, unused imports, import order |
| Types | `Types` | `uv run mypy src tests perf packages` | anything strict mypy rejects, explicit `Any`, untyped imports (`disallow_any_explicit/decorated/unimported`), `# type: ignore` without a code |
| Architecture | `Architecture` | `uv run pytest tests/architecture` (`make arch`) | the AST rules below |
| Smoke | (in `Tests`) | `uv run pytest tests/test_smoke.py` | the app not assembling or an endpoint not routed |
| Build | `Build` | `uv build` | a package that does not build |
| Tests | `Tests` | `uv run pytest` (`make check`; in CI without `tests/architecture`, which has its own job) | unit, integration (PostgreSQL in Docker), migration (`alembic upgrade head` + `alembic check`), deploy steps, data-change trace |
| Image | `Docker` | `docker build` + run against an empty PostgreSQL (`make image`) | an image that does not build, migrate, reach `/api/ready` or report this commit at `/api/version` |
| Commits | `Commits` (PRs) | `python3 scripts/check_commits.py` (`make commits`; hook: `--file`) | a commit subject that is not `type(scope): description` (Conventional Commits) |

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
11. A library in `packages/` imports nothing from `marketplace`; its base modules import only the standard library
    and the library itself, a third-party implementation (bcrypt) only its adapter modules (ADR 0019).

Each rule has a test with a good example and mutated bad ones, so a rule that silently stops working fails too.
