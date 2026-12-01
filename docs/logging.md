# Logging: how the business-process id reaches every line

The decision and its reasons are in [`adr/0008`](../adr/0008-business-process-id-logging.md); this page is how it is
built and how it is checked.

## How it is built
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

## Evidence
- `tests/test_business_process_lines.py` (an unusable incoming id; start-up and shutdown ids),
  `tests/integration/test_logging.py` (logging configured from the shipped `logging.json`: app, SQL,
  COMMIT/ROLLBACK and uvicorn lines carry the request's id; a failed statement with a sentinel value gives a 500 with
  the header and no value in the output), `tests/test_database_unreachable.py`, `tests/test_log_format.py` (a
  multi-line record), and a real uvicorn run, `make logs-demo` →
  `docs/evidence/task2-log-sample.txt` and `task2-log-startup-failure.txt`, where every line has `[bp=…]`.
