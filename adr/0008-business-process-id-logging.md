# 0008 — Business-process id in every log line: asgi-correlation-id

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 2: every log line from any layer, including database operations and their result, must carry the id of the
business process (request), so all operations of one request can be found by it; passing a raw id through every
call is not acceptable.

## Decision Drivers
- Idiomatic Python: a per-request `contextvars.ContextVar` (Python's AsyncLocalStorage) set by a FastAPI/ASGI
  middleware, and a `logging.Filter` that adds it to each record — no parameter threading.
- Less own code to defend; a library that is widely used for exactly this.

## Considered Options
- **`asgi-correlation-id`** — ASGI middleware + `CorrelationIdFilter`. Pros: standard, typed (`py.typed`), the id is
  validated (uuid4) or generated and returned in the response header. Cons: one more dependency.
- **Own ContextVar + ASGI middleware + `logging.Filter`** (~40 lines) — pros: no dependency. Cons: same thing,
  written and tested by us.
- **Replacing the global `LogRecord` factory** (my first attempt) — rejected in review: non-idiomatic, a hidden global
  change for every record in the process.
- **structlog with `bind_contextvars`** — cons: would replace the whole logging setup.

## Decision
`CorrelationIdMiddleware(header_name="X-Business-Process-Id")` is the outermost middleware; `CorrelationIdFilter`
on the console handler; format `[bp=%(correlation_id)s]`. SQLAlchemy events (`after_cursor_execute`, `handle_error`)
log every statement as `db <VERB> <table> -> rows=N in X ms` (no parameter values: they can be personal data).

## Consequences
- The id is not reset after the request, so the global 500 handler (which runs outside user middleware) still logs it;
  under uvicorn every request has its own context anyway.
- A caller may pass its own uuid4 to follow a process across systems; anything else is replaced by a new id.
- Proven by `test_every_log_line_of_a_request_carries_its_business_process_id` (all records of a checkout, SQL lines
  included, carry the same id).
