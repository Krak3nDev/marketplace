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
Chosen: `asgi-correlation-id` — its middleware sets a per-request ContextVar and its log filter adds the id to every
record — because it is the idiomatic, already-tested way to tag every line without threading the id through calls.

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
- How it is built (middleware order, `logging.json`, uvicorn's loggers, SQL lines, the 500 path) and the tests
  and runs that show it: [`docs/logging.md`](../docs/logging.md).
