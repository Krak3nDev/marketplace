# 11 — Task 5: performance and the extracted library

## My prompts (lightly edited)
Prompts are quoted with spelling and punctuation corrected, filler removed, meaning unchanged.
## Spec
`tasks/task5/spec.md` — from the text of Task 5, as the second prompt says; the intent paragraph in my own words is
still to be written by me (the spec says so). The scenarios, rates and targets were proposed by the AI from the
existing endpoints; I have not answered questions about them yet.

## How the AI worked
- Separate session (git worktree, branch `task5/performance` on top of `task4/ci-cd`), in parallel with the other
  tasks; a critic session re-runs the measurements against the assignment and the DoD.
- Built the harness first and committed it, with the bottleneck hypotheses H1–H6 read off the code
  (`tasks/task5/audit.md`), before the baseline: the image is built only from a clean tree, so `/version` names the
  code that ran; every result records that SHA.
- Ran the baseline on the Task 4 image (3 runs), the same mix without login/register (3 runs), one profiled run
  and EXPLAIN of the hot statements, then picked the module by the numbers (70.8 % of the event loop's busy samples in
  bcrypt), extracted it, and measured again on the refactored code.
- Found on the way: the first trial with two py-spy recorders was much slower than the runs without — one recorder
  is used, and the profiled run is not one of the baseline repeats; PostgreSQL refused connections in the baseline
  (`too many clients`: the pool allows 220, the server 100), so the harness now counts refusals and the peak of
  `pg_stat_activity`; the library's tests showed that bcrypt>=5 raises on passwords over 72 bytes while `Password`
  allows 128 characters (an unhandled 500) — now a 422.
- Its first fixes were not enough, and only the stress run showed it: with the pool bounded, at 3× the rates 84 %
  of requests timed out in the pool at a third of the CPU (`after-x3`) — worse than the 52 % before. The harness
  got an "idle in transaction" counter (20 of 20), which led to two more fixes: logins no longer hold their read
  transaction during the hash, and the identity check no longer holds one connection while asking for a second
  (a pool deadlock). The spec got criterion 6 for it; its first wording ("no idle-in-transaction connection at
  3×") turned out too strict once the CPU was the limit (at 99.8 % every in-flight transaction waits for the CPU)
  and was narrowed to "the CPU, not the pool, is the limit".
- Two hashing threads got the 1-CPU container throttled (14–28 s a minute); one thread measured better and became
  the default, the count a setting (`PASSWORD_HASHING_THREADS`).

## Options the AI weighed (in the ADRs, accepted after my review)
- Load and profiling (`adr/0018`): k6 vs Locust; py-spy vs yappi / cProfile inside the app.
- The module (`adr/0019`): a workspace library vs `asyncio.to_thread` in place vs a lower bcrypt cost vs
  extracting the whole auth.
- The database (`adr/0020`): pool 10 + 10 vs raising `max_connections` vs PgBouncer; the index vs rewriting
  `ListMyOrdersQuery`.

## Not done here (needs me)
- Answers on the scenario mix and the targets; `DEFENSE.md` (mine). ADRs 0018–0020 are accepted (2026-12-01, after
  my review of all ADRs); the spec's intent is gathered from my messages (below).

## 2026-12-01 — перевірка виносу хешування і «Намір» у spec із моїх слів

AI: вимір лагу циклу подій до/після і перевірка GIL — `perf/loop_lag.py`, `docs/evidence/task5/loop-lag.md`.

AI звів у «Намір» `tasks/task5/spec.md` мої повідомлення вище. Нових вимог не додано.
