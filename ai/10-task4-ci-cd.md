# 10 — Task 4: CI/CD and deployment

## My prompts (lightly edited)

## My answers to the AI's questions
- **Hosting** (on where to host staging): «Что нам подойдёт, и говорил ли преподаватель, где это можно
  взять?» (original: «что подойдет нам и говорил ли преподователь где мы можем это взять?») — AI checked the assignment texts, the course intro, the announcements and the teacher's showcase repository:
  no provider is named. It compared Render, Cloud Run + Neon and Fly.io (the last two need a payment card) and
  recommended Render — `adr/0014`.
- **Repository visibility** (free-plan branch protection needs a public repository): «Сделать публичным».

## Spec
`tasks/task4/spec.md` — from the assignment text, as I said above; my words are quoted in its «Намір».

## How the AI worked
- Separate session (git worktree, branch `task4/ci-cd` on top of Task 3), in parallel with Tasks 2 and 3; a critic
  session checks the result against the assignment and the DoD.
- Checked the hosting's facts in its docs before writing `render.yaml` (`autoDeployTrigger: checksPass`,
  `healthCheckPath`, free-plan limits: no Shell / jobs / `preDeployCommand`, DB expires after 30 days) and validated the
  Blueprint against Render's JSON schema.
- Found that the image did not start the API at all (`CMD ["marketplace"]` printed "Hello from marketplace!") and that
  `alembic.ini` is not in the image, so migrations are configured in code.
- Found a blue-green trap before writing `/ready`: "ready only at this version's head" would turn the old instance
  unhealthy the moment the new one migrates; ready = at head or database ahead (`adr/0015`).
- Ran the image against PostgreSQL (first start migrates, a restart does nothing, DB stopped → `/api/ready` 503) —
  `docs/evidence/task4-container-start.txt` (also: database ahead of the image → the start skips the upgrade);
  dry-ran the break-demo branches locally —
  `docs/evidence/task4-ci-break-demo.txt`.
- Its own review before handing over found three bugs, each fixed in its own commit: the start crashed when the
  database was ahead of the image (a rollback; Alembic cannot upgrade from an unknown revision); the `Tests` job
  also ran the architecture rules, so one violation showed two red checks; mutation runs (`make mutation`) would
  collect the new tests that need files mutmut does not copy.

## Not done here (needs my accounts)
- Creating the Render account and applying the Blueprint (`docs/deploy.md`), branch protection on `main`, pushing the
  break-demo branches and opening their PRs; `DEFENSE.md` (mine).

## Review by an independent critic (Fable), fixed by the coordinator
| Finding | Fix |
|---|---|
| `main` could never take the stack: `Commits` over `main..head` failed on two published commits (`bfb0984`, `9f1d3fc`) | `scripts/commit-exemptions.txt` (full SHA + reason), reported as exempted; test; ADR 0013 consequence; no rewrite |
| PR into `main` from Task 1 reports only the old job names | merge order top-down (4 → 3 → 2 → 1 → `main`), in the spec |
| Spec over one page, "9 AST rules" | one page, 10 rules |
| Red-run evidence: drafts (unmergeable anyway), no `Build` demo, the protection left on `task4/ci-cd` unmentioned | re-run as ready (non-draft) PRs; `Build` explained; the protection documented — `docs/evidence/task4-ci-red-runs.md` |
| PR #4 said every commit passes the check | corrected |
| Prompts without originals | originals above |

## 2026-12-01 — перевірка стейджу і «Намір» у spec із моїх слів
> ок ты деплой проверил что у нас есть ис тейджинг и что все работает?

> Ты деплой проверил — что у нас есть стейджинг и что всё работает?

AI: деплой `21c1820` після зелених перевірок, 507 опитувань `/api/ready` під час перемикання без жодного не-200,
сценарій користувача на стейджі 20/20 — `docs/evidence/task4-staging-deploy.md`, `make staging-smoke`.

AI звів у «Намір» `tasks/task4/spec.md` мої повідомлення вище і мій підсумок для DEFENSE (оригінал): «научился
практикам ci/cd которео помогает енфорсить рулі на уровне ci среди команды девелоперов, порнял что такое блюгрин деплой
знаю разницу междуstage/prod». Нових вимог не додано.
