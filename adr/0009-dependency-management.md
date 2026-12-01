# 0009 — Dependencies: dishka DI for resources and the current user, a ContextVar for the business-process id

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 2 asks that no use case receive 10–15 threaded parameters. At minimum the initialised resources (the database),
the initiating user and the business-process id must reach the code that needs them, and the way they get there must
be recorded in an ADR.

## Decision Drivers
- dishka was already in the imported code (my commit `efa825f`, the import in `ai/00`), and ADR 0001 names it as a
  reason for the stack. It is familiar, and keeping it costs nothing.
- Time: the business-process id had to reach every log line without touching every call (`ai/08`).
- Strict mypy: dependencies are resolved by type, and an unknown dependency fails when the container is built, not
  in the middle of a request.

## Considered Options
The variants come from the list in the Task 2 text. The AI compared them; my choices are dishka (the stack,
ADR 0001) and asgi-correlation-id («Давай asgi-correlation-id», `ai/08`).
- **dishka container: APP and REQUEST scopes, constructor injection** — pros: each use case declares only its ports
  (`OrderRepository`, `TransactionManager`, `IdProvider`); the engine and pool are APP-scoped, and the session and
  unit of work are REQUEST-scoped and closed by the container; a second storage (the in-memory prototype, ADR 0010)
  is a different provider for the same types. Cons: wiring lives in `main/di`, and a missing provider shows up only
  when the container is built.
- **Explicit context as the first argument of every application function** — pros: nothing is hidden. Cons: every
  command, query, repository and log call would take `ctx`, which is the parameter threading the task warns against,
  and the log lines of SQLAlchemy and uvicorn cannot receive it.
- **A global context registry** — pros: little code. Cons: process-global state is shared between concurrent
  requests unless it is per task, and a per-task registry is exactly a `ContextVar`.
- **For the business-process id only: a ContextVar set by one ASGI middleware, read by a log filter**
  (`asgi-correlation-id`, ADR 0008) — pros: about 0 lines of our own and no change to any signature; it works for every
  logger, including SQLAlchemy events and uvicorn. Cons: implicit, and outside a request the value is `-`.

## Decision
Chosen: dishka for the resources and the current user, and a ContextVar (ADR 0008) for the business-process id,
because use cases then list only their ports and the id never appears in a signature.

## Consequences
- `IdProvider` is REQUEST-scoped and reads the session cookie through `SessionIdSource`. The business-process id is
  not injected: `CorrelationIdMiddleware` sets the ContextVar and `CorrelationIdFilter` in `logging.json` adds it to
  every record. The id is for logs, not for business logic.
- A use case's constructor lists its ports and nothing else. The id appears in no signature, so it cannot be
  forgotten or passed wrongly.
- `main/di/storage.py` chooses the storage, and the commands do not change.
- The responses sent outside the middleware (Starlette's last-resort 500 handler) read the ContextVar themselves
  (`business_process_headers()`).
- Revisit if background jobs appear: they would need to set the ContextVar themselves when a job starts.
