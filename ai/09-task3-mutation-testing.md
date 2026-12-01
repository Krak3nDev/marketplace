# 09 — Task 3: mutation testing

## My prompts (lightly edited)
> Сделай для задания 2 логгер с business-process id, а также мутационное тестирование.

> Самое важное, по-моему, — прикладная и доменная логика, часть инфраструктурных адаптеров и auth.

Originals (verbatim, typos included):
> давай делай логгер с business-process id для задания 2. и плюс делай мутационное тестирование. будет идти

> самое важное я считаю прикладная + доменная логика + некоторые адаптеры инфарструктурные. + auth

## Scope (from my answer)
domain/ and application/ (whole), auth (`application/user`, `infrastructure/session_id_provider.py`,
`infrastructure/hasher.py`, `presentation/web/cookies.py`), adapters where a bug costs money or data
(`infrastructure/payment_provider.py`, `persistence/order_repo.py`, `persistence/types.py`).
Not mutated: `application/common/json_shape.py` (byte-identical copy of my ad-product module).

## How it runs (`make mutation`)
mutmut 3 (fork per mutant, only the tests that cover the mutated function). One PostgreSQL container for all
mutants (`MARKETPLACE_TEST_DB`); excluded from mutation runs: the tests that need a database of their own
(data-change trace, migrations) and the architecture rules (they read the source, and mutmut's trampolines are
not ours). Running the suite twice on one database exposed a test that depended on a fixed email; it is unique now.

## Report
`docs/mutation-report.md` has the score, classifies every survivor as a real gap, equivalent or accepted, and lists
the tests added for the real gaps.

## Result
- **Before:** 896 of 1285 killed (69.7 %); 339 survived, 50 had no covering test.
- **After the first pass:** 1232 of 1285 killed (95.9 %) — superseded: that report called 43 survivors
  equivalent, 19 of them wrongly (see the second pass below). **Final:** 1285 of 1320 killed (97.3 %) on `2e1b0ff`.
- **Real bug-shaped gap:** moving a category to another parent was never checked
  (`parent_category_id = None` survived).
- **Common gaps:**
  - tests asserted the status code only, not the problem detail or the outcome's fields;
  - no test sat exactly on a value-object boundary.

## How the AI worked
- **Triage:** dumped the diff of every survivor with `mutmut show`, grouped them by function and by kind of
  change, then read each group.
- **Checks:** before writing a test, checked whether a mutant can change behaviour at all (e.g. PostgreSQL ignores
  case in `date_trunc`, and `EXISTS` ignores its select list).
- **Proof:** the `ORDER BY` test was confirmed by removing `ORDER BY` by hand and watching the test fail.

## Second pass: the missing E2E level and an honest report

### My prompts (spelling corrected)

### What the AI did (second pass; superseded numbers are kept as history)
- **Split the work.** One agent per task in its own git worktree. This branch is stacked on Task 1
  (`origin/task1/artifacts` merged in); the Task 2 logger is merged later by the coordinator, and
  `make mutation` is run again after that merge.
- **E2E level (it was missing).** `tests/e2e` starts uvicorn as a separate process on a PostgreSQL
  testcontainer migrated with `alembic upgrade head`, waits for `/api/health`, and runs two journeys over real
  HTTP: the full purchase, and the forged-webhook / cancel path. `make e2e`; included in `make test`
  (`adr/0012-…`).
- **One command builds everything.** The integration tests now build their schema with `alembic upgrade head`
  instead of `create_all`. `make mutation` migrates its shared database once.
- **Branch coverage.** `make coverage` (pytest-cov, `--cov-branch`) → `docs/evidence/coverage.txt`.
- **Mutation report made true** (`docs/mutation-report.md`). 19 survivors had been labelled "equivalent" even
  though an input could tell them apart. Each was killed by a unit test or its dead code was removed; the
  remaining "equivalent" rows were re-checked one by one with `mutmut show`.
- **Result (measured on `7439e87`):** 1279 mutants, 1245 killed, 34 survived (24 equivalent, 10 accepted,
  0 real gaps): 97.3 %, 99.2 % without the equivalent ones. The first-pass numbers above (43 "equivalent")
  are superseded.
- **Evidence for "before".** The first run's survivor list is committed as
  `docs/evidence/mutation-survivors-run1.txt`; it cannot be regenerated from any commit.

### Critic (Fable) findings fixed
| Finding | Fix |
|---|---|
| No E2E tests: every HTTP test is in-process (`ASGITransport`) | `tests/e2e`, `make e2e`, part of `make test` |
| `make test` does not run migrations: the schema came from `metadata.create_all` | integration fixture runs `alembic upgrade head`; e2e migrates its own database |
| No branch coverage numbers | `make coverage`, numbers in `tasks/task3/spec.md` and the report |
| Equivalent table: the `date_trunc` / `to_char` row said 3 but lists 2 mutants (rows summed to 44, not 43) | report rewritten from `docs/evidence/mutation-survivors.txt`, rows add up |
| 9 outcome ids set to `None` called equivalent | `tests/application/test_catalog_commands.py` checks every outcome by equality |
| 6 default exception messages called equivalent | defaults were dead code: removed; `tests/domain/test_exceptions.py` |
| 4 `now=None` at checkout called equivalent ("server default") | `tests/application/test_checkout_command.py` kills 3; the 4th (the draft's `updated_at`, which `submit` replaces) really is equivalent, for that reason |
| "Before" score not reproducible from any commit | raw list committed, the report says how it was produced |
| No top-3 audit with mutant, test and commit | `tasks/task3/audit.md` |

Found by the AI while re-checking the remaining "equivalent" rows: `log_out` with `if session_id or True` was
also called equivalent, but an empty id reached the repository. The fake now records lookups and the mutant is
killed.

The AI's own mistake: the e2e test first expected `204` from `POST /auth/logout`, but the API returns `200`.
The assertion was corrected to match the API; the API was not changed.

### Third pass: after merging Task 2 (coordinator)

| Step | Result |
|---|---|
| Task 2 merged (`60a97b0`) | 1311 mutants, 45 survived: 11 new ones were the log lines of pay, fulfil and cancel, which no test read → `test_each_order_transition_logs_what_happened_to_which_order` (`3fcc00e`) |
| Task 2 race fixes merged (`9f1d3fc`) | 39 survived + 2 with no test: the `UniqueViolation` branch of payment had no unit test; `by_transaction_id` was observable only on an order that can no longer be paid → two tests (`d7808b7`) |
| Second critic (Fable) on this branch | fixed: `by_id` 12 is equivalent (one table), not "accepted"; `datetime.now(None)` is not equivalent and its reason is honest now; `make mutation` writes only the survivors, the report is by hand; the first-run table's unitemised ~42 mutants are stated; spec cut to one page; `fulfill_order` now locks the order row (`6781b29`) |
| First run on `d7808b7` | 1286 killed / 34 survived — off by one: an equivalent mutant (`CancelOrderCommand` 14) was counted as killed; the third review's two runs gave 35 |
| Final (`2e1b0ff`, same code) | 1320 mutants, 1285 killed, 35 survived (25 equivalent, 10 accepted, 0 gaps): 97.3 %, 99.2 % without the equivalent ones |

## 2026-12-01 — «Намір» у spec із моїх слів

AI звів у «Намір» `tasks/task3/spec.md` мої повідомлення вище (весь код, пріоритети) і мій підсумок для DEFENSE
(оригінал): «понял важность мутационного тестирования, которое показывает какой функционал я не покрыл тестами во 2
работе». Нових вимог не додано.
