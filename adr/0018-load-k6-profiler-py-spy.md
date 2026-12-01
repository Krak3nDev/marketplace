# 0018 — Load and profiling: k6 (open model) in Docker, py-spy as a sidecar, pg_stat_statements

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 5 asks for a baseline with p50/p95/p99, repeats and their spread, CPU against waiting, RAM, and a database
analysis, all on a really running system, reproducible with `make load` / `make profile` (`tasks/task5/spec.md`,
criteria 1–3). The system is the Task 4 image (`marketplace start`, one uvicorn process) on PostgreSQL 16.

## Decision Drivers
- **Arrivals must not wait for the server.** A closed-loop tool (each virtual user waits for its answer before the
  next request) sends less when the server slows down, so the slow periods are under-sampled ("coordinated
  omission") and p99 looks better than users see it. The spec gives target *rates* per scenario.
- **Per-scenario percentiles and a machine-readable summary**, so `perf/run.py` can aggregate runs.
- **Nothing installed on the host beyond Docker and uv**, the same as the rest of the project; the production image
  must not get a profiler or extra capabilities.
- **The profiler must see waiting, not only CPU**: an async server that is slow because it waits looks idle in an
  on-CPU profile.

## Considered Options
- **k6 (`grafana/k6:0.57.0` in Docker), `constant-arrival-rate` per scenario.** Pros: an open model with exact
  per-scenario rates; reports `dropped_iterations` when it runs out of virtual users (saturation is visible);
  `p(50)/p(95)/p(99)` per tag and a JSON summary; HMAC for the signed webhook is built in (`k6/crypto`); runs from an
  image, nothing to install. Cons: scenarios are JavaScript, outside strict mypy and ruff; its percentiles are per
  run, so the spread across runs is computed by `perf/run.py`.
- **Locust.** Pros: Python, the project's language; a familiar web UI. Cons: closed model by default (users wait for
  answers; an arrival-rate shape needs custom code), and a heavy dependency tree (gevent, Flask) in the dev group.
- **py-spy as a sidecar (`perf/pyspy.Dockerfile`, `--pid=container:t5-api --cap-add SYS_PTRACE`), `--nonblocking
  --idle --threads`.** Pros: attaches to the running server with no code change; `--idle` keeps the event loop's
  `select()` samples, so "waiting" vs "running" is a count; `--nonblocking` does not pause the process. Cons:
  nonblocking samples can be torn (py-spy reports a few hundred errors per run). One recorder only (a trial
  with two at once was a much slower run; baseline runs without any profiler later swung as much, so the cause
  is not proven, but one is enough): the flame graph is drawn from its samples by `perf/run.py`. The profiled run is a separate run, not one of the baseline repeats.
- **yappi / cProfile inside the app.** Pros: wall and CPU time per function. Cons: needs code in the image and a way
  to switch it on; deterministic profilers slow every call, which distorts an async server's latencies.
- **`pg_stat_statements` + `EXPLAIN (ANALYZE, BUFFERS)`** for the database (no real alternative was weighed):
  `pg_stat_statements` ranks the statements of the real load by total time, EXPLAIN shows their plans.

## Decision
Chosen: k6 (open model, one constant-arrival-rate executor per scenario) in Docker, py-spy as a sidecar, and
`pg_stat_statements` + `EXPLAIN`, because arrivals must not wait for a slow server, the profiler must see waiting as
well as CPU, and nothing has to be added to the image.

## Consequences
- One nonblocking py-spy recorder; `pg_stat_statements` reset before each run and dumped after it; all driven by
  `perf/run.py` (`make load-up`, `load`, `profile`, `explain`, `load-down`).
- Fixed CPU limits (API 1, DB 2, k6 2) make runs comparable on a shared laptop, but the numbers are the laptop's,
  not staging's; the comparison before/after is what counts. Other containers on the host are recorded per run.
- k6 counts a refused or failed request as an error, so a saturated server shows up as errors and dropped
  iterations, not as a nicer latency.
- The JS scenarios are not type-checked; `perf/run.py` is (strict mypy covers `perf/`).
- Revisit if the API gets several worker processes: py-spy would need one recorder per process.
