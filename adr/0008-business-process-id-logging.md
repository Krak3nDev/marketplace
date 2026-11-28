# 0008 — Business-process id in every log line: asgi-correlation-id

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 2: every log line from any layer, including database operations and their result, must carry the id of the
business process (request), so all operations of one request can be found by it. Passing a raw id through every
call is not acceptable.

## Decision Drivers
- Idiomatic Python: a per-request `contextvars.ContextVar` (Python's AsyncLocalStorage) set by a FastAPI/ASGI
  middleware, and a `logging.Filter` that adds it to each record, with no parameter threading.
- Less of our own code to defend; a library that is widely used for exactly this.

## Considered Options
- **`asgi-correlation-id`** — ASGI middleware + `CorrelationIdFilter`. Pros: standard and typed (`py.typed`); the id
  is validated (uuid4) or generated, and returned in the response header. Cons: one more dependency.
- **Own ContextVar + ASGI middleware + `logging.Filter`** (~40 lines) — pros: no dependency. Cons: the same thing,
  written and tested by us.
- **Replacing the global `LogRecord` factory** (my first attempt) — rejected in review: non-idiomatic, a hidden global
  change for every record in the process.
- **structlog with `bind_contextvars`** — cons: would replace the whole logging setup.

## Decision
- `CorrelationIdMiddleware(header_name="X-Business-Process-Id")` is the outermost middleware. `CorrelationIdFilter` is
  on the one console handler in `logging.json`, with the format `… [bp=%(correlation_id)s] %(name)s:%(lineno)d - …`.
  Its formatter (`BusinessProcessFormatter`) continues every extra physical line of a record, such as a traceback
  uvicorn logs when the start-up fails, with `[bp=<id>] | `.
- The lifespan starts a business process of its own, so the start-up check and its failure have an id too; the
  shutdown (closing the container) starts another one.
- The `asgi_correlation_id` logger is at ERROR: its warning about an unusable incoming id is written before the
  new id is set, so it was the one line of a request with `bp=-`. The new id is in the access line and the header.
- uvicorn's loggers (`uvicorn`, `uvicorn.error`, `uvicorn.access`) have no handlers of their own and propagate to
  that handler. Every way of starting the server uses the file: the `marketplace` console script (the Docker CMD)
  passes `log_config`, `make run` and docker compose pass `--log-config`, and the app factory applies it again in case
  uvicorn was started without it. `marketplace/__init__.py` defines nothing, so `marketplace.main.log` in the file
  resolves to the package even before the app is imported (`tests/test_run_targets.py`).
- SQLAlchemy engine events log every statement as `db <VERB> <tables> -> rows=N in X ms`, every `db COMMIT` /
  `db ROLLBACK`, and a failure as `db <VERB> <tables> failed: <driver error class>` (or `db connection failed: …`).
  The engine has `hide_parameters=True`, so SQLAlchemy leaves its parameter list out of error texts. PostgreSQL's own
  message can still repeat a value (the DETAIL of a unique violation), so no log line prints an exception message.
- Unexpected errors: `UnexpectedErrorMiddleware` (inside the correlation middleware) answers 500 problem+json
  (503 `INFRA_DATABASE_UNAVAILABLE` when the database cannot be reached) with the id header and logs ONE line: the exception type, the driver error class, the SQL verb and tables (or the
  innermost source line), and never a message. It does not re-raise, so the server prints no second, multi-line
  traceback.

## Consequences
- No parameter values reach the log from our code or a request's 500: the SQL lines name only verbs and tables, and
  the 500 line names only types. The price is that an unexpected error has no traceback in the log and has to be
  reproduced locally. One traceback is still printed: uvicorn's, when the start-up fails. It contains the
  connection error (host and port, no credentials), and every line of it carries the start-up id
  (`docs/evidence/task2-log-startup-failure.txt`).
- Only lines outside any request and outside the lifespan's own work carry `bp=-`: uvicorn's "Started server
  process", "Uvicorn running on", "Shutting down" and the like, and asyncio's "Using selector" (the list is in
  `tasks/task2/audit.md`). `make logs-demo` fails if a `bp=-` line appears while the server serves requests.
- A caller may pass its own uuid4 to follow a process across systems; anything else is replaced by a new id.
- Proof: `tests/test_business_process_lines.py` (an unusable incoming id; start-up and shutdown ids),
  `tests/integration/test_logging.py` (logging configured from the shipped `logging.json`: app, SQL,
  COMMIT/ROLLBACK and uvicorn lines carry the request's id; a failed statement with a sentinel value gives a 500 with
  the header and no value in the output), `tests/test_database_unreachable.py`, `tests/test_log_format.py` (a
  multi-line record), and a real uvicorn run, `make logs-demo` →
  `docs/evidence/task2-log-sample.txt` and `task2-log-startup-failure.txt`, where every line has `[bp=…]`.
