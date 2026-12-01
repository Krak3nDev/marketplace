# 0019 — The most vulnerable module, password hashing, becomes the library `packages/password-hashing`

- **Status:** accepted
- **Date:** 2026-11-28

## Context
The baseline (`docs/evidence/task5/baseline/summary.md`, 3 runs at `a4dce2e`) misses every target: the whole mix has
p50 102 ms, p95 936 ms [359–1053 across runs], 0.63 % errors. The profile
(`docs/evidence/task5/baseline-profile/profile.md`) puts 70.8 % of the event loop's busy samples into
`infrastructure/hasher.py` (`bcrypt.checkpw` / `hashpw`), called synchronously from `async` handlers in the one
uvicorn process: each login or registration stops the loop for ~0.2 s, so every request that arrives meanwhile
waits. The same mix without login and register (2.5 of ~98 req/s) has p95 ≈ 16 ms
(`baseline-without-login-register`). Task 5 asks to extract the most vulnerable module into a library, its
dependencies (DB / resources) injected, with a typed public contract, and the base module not knowing the
implementations.

## Decision Drivers
- The fix the data asks for: the hash must leave the event loop, and how many run at once must be bounded (each
  holds a CPU for its whole duration).
- The resource that makes this possible (a thread or process pool: its size, its lifetime, its shutdown) belongs to
  the application, so it is injected, not created inside the library.
- The library must not import `marketplace`, and its core must not import bcrypt, so another algorithm (argon2) or
  another runner (a process pool) is a new adapter, not a change of the core. Both are checked: AST rule 11
  (`tests/architecture/test_library_boundary.py`).
- Strict mypy across the boundary; the domain keeps its own port (`domain/entities/user/hasher.py`), so domain and
  application do not depend on the library either.

## Considered Options
- **A uv workspace member `packages/password-hashing` (import `password_hashing`): Protocols `HashAlgorithm` and
  `BlockingRunner` (`contract.py`), the core `AsyncPasswordHasher(algorithm=, runner=, max_concurrent=)`, adapters
  `ExecutorRunner(executor)` and `BcryptAlgorithm(rounds=)` (extra `[bcrypt]`).** Pros: the core is stdlib-only and
  tested against fakes of its Protocols; the app wires it in `main/di/providers.py` (`PasswordHashingProvider`:
  the `ThreadPoolExecutor` is an APP-scoped dishka resource shut down with the container); the domain port is
  adapted by `infrastructure/hasher.py`. Cons: one more `pyproject.toml`; the Dockerfile copies the member's
  `pyproject.toml` before the dependency layer; mutmut 3.9 maps mutants only under `./`, `src/` or `source/`, so the
  library is out of `make mutation` and relies on its own tests (`packages/password-hashing/tests`).
- **Keep the module in the app, just call `asyncio.to_thread(bcrypt.checkpw, …)`.** Pros: a two-line fix with the
  same latency effect. Cons: the default executor is shared with everything else (psycopg's `getaddrinfo` already
  runs there), nothing bounds concurrent hashes, and the task's extraction with injected resources is not done.
- **Lower the bcrypt cost (12 → 10).** Pros: 4× less CPU per login, no code change. Cons: weaker stored hashes for
  a performance problem that is about *where* the hash runs, not how long; the loop would still stop, for 50 ms.
- **Extract the whole auth (sessions + hashing).** Pros: a bigger, "more complete" module. Cons: the sessions are
  not what the data shows as slow (`UPDATE sessions` 0.04–0.06 ms each in the baseline's `pg_stat_statements`), and they are tied to
  the app's tables and cookies; extracting them would move SQL into the library.

## Decision
Chosen: a uv workspace member with Protocols, a stdlib-only core and adapters, with the thread pool and bcrypt injected
by the application, because the hash leaves the event loop while the library knows no implementation of its ports.

## Consequences
- Good: the event loop keeps serving while a hash runs, and every latency target of the spec is met; a password
  over bcrypt's 72-byte limit is a 422 instead of an unhandled 500.
- Bad: a hash still costs ~0.2 s of CPU, so on a 1-CPU instance logins compete with requests; more than one hashing
  thread there makes it worse. A flood of logins queues without a bound: `/auth/login` has no rate limit.
- Watch: `HashingConfig` (threads, concurrent hashes, bcrypt cost 12; one thread by default,
  `PASSWORD_HASHING_THREADS`) must follow the instance's CPU count; it is wired in `main/`.
- The measurements behind this ADR: `tasks/task5/audit.md`, section «Докази до ADR 0019 і 0020».
