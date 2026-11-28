# Task 4 evidence: CI really fails on violations, and a red check blocks the merge

`scripts/ci-break-demo.sh --push task4/ci-cd` builds seven throwaway branches, each breaking exactly **one** gate in
a fresh clone without git hooks (the contributor CI has to stop), and checks locally that only that gate fails.

## Ready PRs (not drafts) — the record that counts
Opened as ready PRs into `task4/ci-cd`, so nothing but a red required check can block them. CI of each is red on
exactly its job and green on the other seven; `gh pr view <n> --json isDraft,mergeStateStatus` → `false`, `BLOCKED`.

| PR | Red job (run) | Green jobs | Merge state |
|---|---|---|---|
| [#12](https://github.com/Krak3nDev/marketplace/pull/12) | **Format** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187079874/job/141109280034)) | 7 | BLOCKED |
| [#13](https://github.com/Krak3nDev/marketplace/pull/13) | **Lint** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187084051/job/141109291907)) | 7 | BLOCKED |
| [#14](https://github.com/Krak3nDev/marketplace/pull/14) | **Types** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187086361/job/141109299685)) | 7 | BLOCKED |
| [#15](https://github.com/Krak3nDev/marketplace/pull/15) | **Architecture** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187090460/job/141109312460)) | 7 | BLOCKED |
| [#16](https://github.com/Krak3nDev/marketplace/pull/16) | **Tests** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187093752/job/141109322472)) | 7 | BLOCKED |
| [#17](https://github.com/Krak3nDev/marketplace/pull/17) | **Docker** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187097606/job/141109333655)) | 7 | BLOCKED |
| [#18](https://github.com/Krak3nDev/marketplace/pull/18) | **Commits** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46187100187/job/141109341673)) | 7 | BLOCKED |

The base `task4/ci-cd` was given the same 8 required checks as `main` for this
record (administrators not enforced there, so the coordinator can still push the branch); `main` itself is protected as
below. Green reference: PR [#4](https://github.com/Krak3nDev/marketplace/pull/4), all eight jobs pass.

**`Build` has no separate red run.** Every job installs the package (`uv sync`, an editable build of the project), so a
change that breaks `uv build` (e.g. a broken `pyproject.toml`) turns every job red, not `Build` alone. The `Build` job
itself is the last line for what an editable install does not exercise (sdist/wheel contents). Locally the lefthook
`build` step rejects such a commit (checked by the Task 1 review: broken `pyproject.toml` → rc 1).

## First round (drafts, superseded)
The same seven branches were first opened as drafts; the review pointed out that a draft cannot be merged anyway,
so the BLOCKED state there does not prove anything by itself. The runs are the same outcome:

| PR | Red job (run) | Green jobs | State |
|---|---|---|---|
| [#5](https://github.com/Krak3nDev/marketplace/pull/5) | **Format** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184171641/job/141100223246)) | 7 | BLOCKED (draft) |
| [#6](https://github.com/Krak3nDev/marketplace/pull/6) | **Lint** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184176534/job/141100238219)) | 7 | BLOCKED (draft) |
| [#7](https://github.com/Krak3nDev/marketplace/pull/7) | **Types** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184179537/job/141100248027)) | 7 | BLOCKED (draft) |
| [#8](https://github.com/Krak3nDev/marketplace/pull/8) | **Architecture** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184183025/job/141100258394)) | 7 | BLOCKED (draft) |
| [#9](https://github.com/Krak3nDev/marketplace/pull/9) | **Tests** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184186725/job/141100270028)) | 7 | BLOCKED (draft) |
| [#10](https://github.com/Krak3nDev/marketplace/pull/10) | **Docker** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184191143/job/141100283813)) | 7 | BLOCKED (draft) |
| [#11](https://github.com/Krak3nDev/marketplace/pull/11) | **Commits** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184194879/job/141100294509)) | 7 | BLOCKED (draft) |

## Branch protection of `main` (`gh api repos/Krak3nDev/marketplace/branches/main/protection`)
- required status checks: Format, Lint, Types, Architecture, Tests, Build, Docker, Commits
- pull request required: True (0 approvals: a solo project, the gate is the CI)
- enforced for administrators: True; force pushes: False; deletion: False

All demo PRs were closed and their branches deleted after this record; the runs stay available at the links.
