# 08 — Task 2: logger bound to a business-process id

Each prompt is given twice: as I typed it (**original**, verbatim with its typos; the first three are from commit
`355fa6b`, `git show 355fa6b:ai/08-task2-business-process-logging.md`) and **edited** (spelling and punctuation
corrected, filler removed, meaning unchanged).

## My prompts
**Original:**
> давай делай логгер с business-process id для задания 2. и плюс делай мутационное тестирование. будет идти

**Edited:**
> Сделай для задания 2 логгер с business-process id, а также мутационное тестирование.

[interrupting the AI's first file, which replaced the global LogRecord factory]

**Original:**
> разве ты правильно делаешь? как это в пайтоне идиоматично делают и разве не через мидлварь? фастапишный.

**Edited:**
> Ты точно делаешь правильно? Как это идиоматично делают в Python — разве не через middleware FastAPI?

AI: the idiomatic way is a middleware setting a ContextVar + a logging.Filter; there is a standard library for it
(asgi-correlation-id); the record-factory replacement was non-idiomatic. Options: the library or ~40 lines of our own.

**Original:**
> давай asgi-correlation-id

**Edited:**
> Давай asgi-correlation-id.

## Acceptance criteria (from the Task 2 text)
1. Every log line of a request, from any layer, carries the same business-process id — including database operations
   and their result.
2. The id is not threaded through calls by hand.
3. The id is returned in the response (`X-Business-Process-Id`); a usable incoming id is kept, otherwise a new one.

## Task 2 completed after the critic's review (my prompts)

AI's question (verbatim): «Задание 2 требует сначала прототип на статических данных, потом БД. В истории такого этапа
нет: код сразу работал с БД. Что делаем?» Options offered: «In-memory адаптер + честно (Recommended)» — in-memory
implementations of the repository ports behind `MARKETPLACE_STORAGE=memory`, all API scenarios work without a DB, and
the spec and DEFENSE say honestly that the prototype came after the DB; «Только обоснованный отказ» — no code, a
written reason in the spec, with the risk that «схема БД без API прототипом не вважається».
My answer (the option I picked, verbatim):
> In-memory адаптер + честно (Recommended)

## What the AI did (one Opus session for Task 2, branch `task2/business-process-logging`)
Each finding of the critic, what it became, and its proof:

| Critic finding | Fix | Commit | Proof |
|---|---|---|---|
| A failed statement's 500 logged the SQL with bound parameters (a session id) | `hide_parameters=True`; the 500 is one line with types and the SQL verb/tables only, and is not re-raised (no second uvicorn traceback) | `3bf218b`, `2bc7624` | `test_a_failed_statement_logs_no_values_and_the_500_carries_the_id`, `test_bound_parameters_are_hidden_but_a_driver_message_can_repeat_a_value` |
| uvicorn's own lines had no id | `logging.json` takes over the `uvicorn*` loggers; the `marketplace` script / Docker CMD, `make run` and compose use the file | `2bc7624`, `14cae6d` | `test_uvicorn_lines_go_through_the_same_handler_even_without_log_config`; `make logs-demo` → `docs/evidence/task2-log-sample.txt` |
| The 500 response had no `X-Business-Process-Id` | the guard sits inside the correlation middleware; the last-resort handler sets the header | `2bc7624` | the same 500 tests |
| No COMMIT / ROLLBACK lines | engine `commit` / `rollback` events | `3bf218b` | `test_shipped_config_puts_the_business_process_id_on_every_line` |
| `db SELECT SELECT` for subqueries | `describe_statement()`: verb + every FROM/JOIN table | `3bf218b` | `test_a_statement_is_described_by_its_verb_and_tables` |
| The log test attached the filter itself | tests configure logging from the shipped `logging.json` and read the handler's output | `2bc7624` | `tests/integration/test_logging.py` |
| No fail-fast at start-up | the lifespan opens the pool and runs `SELECT now()` | `2a60d54` | `test_startup_fails_fast_when_the_database_is_unreachable` |
| compose published Postgres on 5432 | `127.0.0.1:55432` (`POSTGRES_HOST_PORT`) | `14cae6d` | `docker-compose.yaml`, `env.dist` |
| No static-data prototype | in-memory adapters, `MARKETPLACE_STORAGE=memory` (ADR 0010) | `2a60d54` | `tests/integration/test_memory_storage.py` |

The second review (the advisor) found two more problems, fixed in `4c1caac` and `b7ed57b`. First, uvicorn's
start-up failure traceback had lines without the id; the formatter now tags every physical line
(`tests/test_log_format.py`, `docs/evidence/task2-log-startup-failure.txt`). Second, ADR 0008 claimed that no
exception text carries a value, but PostgreSQL's DETAIL repeats one; the claim was corrected and a test now shows it.
`make logs-demo` now also restarts the database (pool_pre_ping) and starts once without it.

Found by the AI while doing the audit (statement counts): category ancestors were one SELECT per tree level (an N+1),
and every command wrote the session expiry twice. Both were fixed in `b554477` (`tests/integration/test_sql_statement_counts.py`).
The artifacts are `tasks/task2/spec.md`, `tasks/task2/audit.md` and ADRs 0009 and 0010 (0016 and 0017 after the
third review, below), plus an update to 0008 so that every claim in it is true. DEFENSE.md is mine to write.

## Third review (an independent AI critic of Task 2; fixed by an Opus session, branch `task2/business-process-logging`)
The critic review the third prompt above asks for. The findings are the critic's; the AI fixed each one with a
test or evidence.

| Critic finding | Fix | Commit | Proof |
|---|---|---|---|
| `make run` / `make run-memory` crashed: `Unable to configure formatter 'colored'`; under `uvicorn --log-config`, `marketplace.main` resolved to the function `main()` in `marketplace/__init__.py` | `__init__.py` defines nothing; the console script is `marketplace.main.run:run`; `make run` takes `HOST` / `PORT` | `113e0e5` | `tests/test_run_targets.py` (a fresh process: `dictConfig` after `import marketplace`, and the `make run-memory` recipe answering `/api/health`) |
| 6 parallel registrations of one email: `[201, 409×4, 500]` | SQLSTATE 23505 at flush / commit (and in `SQLOrderRepository.save`) → rollback + `UniqueViolation`; register, open shop and the payment webhook return their own 409 outcome; the in-memory unit of work checks the same keys | `9c92b5a` | `tests/integration/test_unique_races.py` |
| A request with an unusable incoming id logged one line with `bp=-` (`asgi_correlation_id` warns before the id is set); the lifespan comment claimed the shutdown had its own id | that logger at ERROR in `logging.json`; the shutdown starts a new id | `d71277e` | `tests/test_business_process_lines.py`; `make logs-demo` fails on `bp=-` while serving |
| A database outage was a 500 `INFRA_SERVER_UNEXPECTED` | 503 `INFRA_DATABASE_UNAVAILABLE` for a source failure, one log line without values | `856ecba` | `tests/integration/test_database_outage.py`, `tests/test_database_unreachable.py` |
| No ADR on the database; the read side's SQL in `application/` not defended against «SQL і транзакції — лише в репозиторіях/DAO» | ADR 0016 and ADR 0017 (both proposed), AST rule 10 (no SQLAlchemy / psycopg in routes, domain, common) | `504bde1`, `418a8ba` | `tests/architecture/test_sql_boundaries.py` |
| spec longer than a page; prompts only in edited form | spec cut to one page, details moved to the audit; this file keeps the originals verbatim next to the edited ones | `git log -- tasks/task2/spec.md` | `tasks/task2/spec.md`, the sections above |

Evidence regenerated after the fixes: `f23798a` (`make logs-demo`).

## 2026-12-01 — «Намір» у spec із моїх слів

AI звів у «Намір» `tasks/task2/spec.md` мої повідомлення вище (middleware, asgi-correlation-id, in-memory) і мій
підсумок для DEFENSE (оригінал): «научился логировать правильно данные. научился правильно всытраивать архитектуру и
декомпомизровать модулию», «понял важность глобалньоо exceptnion handler». Нових вимог не додано.
