# 0011 — Mutation testing with mutmut, on one shared PostgreSQL per run

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 3 requires mutation testing (the assignment names Stryker, PIT, mutmut and cosmic-ray) and a report that
classifies every surviving mutant. Stryker (JS/.NET/Scala) and PIT (JVM) do not run Python, so only mutmut and
cosmic-ray apply. Most behaviour is checked by integration tests on PostgreSQL (`tests/integration`), so
mutants need a database. What to mutate was my call: «Самое важное, по-моему, — прикладная и доменная логика, часть
инфраструктурных адаптеров и auth» (`ai/09-task3-mutation-testing.md`).

## Decision Drivers
- My prompt did not name a tool; the AI picked mutmut, and cosmic-ray was not tried. The choice was made
  without a hands-on comparison and is open to review. The cosmic-ray facts below are the AI's general
  knowledge of the tool, not checked against its documentation or a trial run in this work.
- Run time: ~1300 mutants against a suite that takes about a minute. Only an approach that runs a subset of
  the tests per mutant finishes in minutes.
- One command to reproduce (`make mutation`), configured in `pyproject.toml` like the rest of the tooling.

## Considered Options
- **mutmut 3** — pros: runs only the tests that cover the mutated function (it records which tests call which
  function); forks one process per mutant, in parallel on all cores; `[tool.mutmut]` in `pyproject.toml`;
  `mutmut show` gives each survivor's diff. Cons: it rewrites the source into trampolines, so the AST
  architecture rules (which read the source) cannot run under it; parallel mutants share whatever the tests
  share, here one database; its output (`mutants/`) is a copy of the project.
- **cosmic-ray** — pros: a session database (results survive an interrupted run), pluggable operators,
  distributed workers. Cons: each mutant runs the whole test command by default, which would be hours at this
  suite size; more steps (init, baseline, exec, report). Not tried.

Database per run:
- **One PostgreSQL container for the whole run** (`MARKETPLACE_TEST_DB`, migrated once before the first
  mutant) — pros: no container start per mutant. Cons: tests must not depend on a fresh database (one did,
  a fixed email, and was fixed); tests that need a database of their own (data-change trace, migrations) are
  skipped in mutation runs.
- **A testcontainer per mutant** (what `make test` does once) — pros: full isolation. Cons: a few seconds of
  container start for each of ~1300 mutants, more than the tests themselves.

## Decision
Chosen: mutmut 3 over the scope I set, with one shared PostgreSQL per run started by `make mutation`, because it runs
only the tests that cover each mutant and so finishes in minutes on this suite.

## Consequences
- The scope: `domain/`, `application/` (without the byte-identical `json_shape.py`), auth (`session_id_provider.py`,
  `hasher.py`, `presentation/web/cookies.py`) and the adapters where a bug costs money or data (`payment_provider.py`,
  `persistence/order_repo.py`, `persistence/types.py`); the list lives in `[tool.mutmut]` of `pyproject.toml`.
- `make mutation` takes 3–4 minutes here; the report is `docs/mutation-report.md`.
- Skipped in mutation runs, and still run by `make test`: architecture rules, data-change trace, migration
  tests, e2e (the server process runs unmutated code, so it cannot kill a mutant).
- Mutants in code outside the scope (presentation other than cookies, `main/`, other repositories) are not
  measured. Integration and e2e tests cover that code, but nothing checks how strong those tests are there.
- Code added later inside the scope (for example the Task 2 logging) changes the mutant count. The report
  states the commit each run was measured on.
- Revisit if the suite grows beyond what per-function test selection keeps fast, or if a resumable run is needed:
  then cosmic-ray's session database is the reason to try it.
