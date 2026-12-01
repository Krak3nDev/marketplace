# Does the hash still block the event loop? (`perf/loop_lag.py`, 2026-12-01)

Four logins at once; meanwhile a ticker asks the event loop to run it every 5 ms, as a cheap request would. Its lag
is what every other request waits. Then the GIL: two hashes in two threads at once against one hash alone. Run on the
laptop (Apple M5 Pro, 18 cores, no CPU limit), bcrypt cost 12, at `ed82fc4` + this script.

| 4 logins at once | took | loop lag p50 / max | ticks served |
|---|---|---|---|
| before: bcrypt on the event loop | 0.90 s | 895.7 / 895.7 ms | 1 |
| after: the library, 1 thread(s) | 0.87 s | 0.7 / 2.0 ms | 154 |
| after: the library, 2 thread(s) | 0.45 s | 0.6 / 0.9 ms | 82 |

GIL: one hash 0.20 s; two hashes in two threads at once 0.22 s (bcrypt 5.0.0)

- **Before** (bcrypt called from an `async` handler, as up to `2888a0a`): the loop ran nothing until all four hashes
  were done — one tick in ~0.9 s.
- **After** (`AsyncPasswordHasher` + `ExecutorRunner` over a thread pool): the loop keeps answering within
  milliseconds while the hashes run.
- **GIL**: two hashes in two threads take about as long as one, so bcrypt releases the GIL while hashing — a thread
  pool is enough; a process pool would only add start-up and pickling. Two threads finish four logins about twice as
  fast here, on 18 cores; on the 1-CPU staging and load container they compete for that CPU, so one thread is the
  default there (`tasks/task5/audit.md`).

The same pattern is the usual one in Python: `asyncio.to_thread`, `loop.run_in_executor`, or Starlette's
`run_in_threadpool` (how FastAPI runs a plain `def` endpoint). Common password-hashing libraries (`bcrypt`,
`argon2-cffi`, `pwdlib`) have no async API. The library adds its own pool and a bound on concurrent hashes
(`adr/0019`).
