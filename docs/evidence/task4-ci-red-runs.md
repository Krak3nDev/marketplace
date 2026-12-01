# Task 4 evidence: CI really fails on violations, and a red check blocks the merge

`scripts/ci-break-demo.sh --push task4/ci-cd` builds seven throwaway branches, each breaking exactly **one** gate in
a fresh clone without git hooks (the contributor CI has to stop), and checks locally that only that gate fails.
In this run the local re-check of the `Tests` gate on the other six branches was left out: the machine's Docker
timed out creating containers under unrelated load. CI ran every gate on every branch (below).

## Ready PRs (not drafts) — the record that counts
Opened as ready PRs into `task4/ci-cd`, so nothing but a red required check can block them. CI of each is red on
exactly its job and green on the other seven; `gh pr view <n> --json isDraft,mergeStateStatus` → `false`, `BLOCKED`.

| PR | Red job (run) | Green jobs | Merge state |
|---|---|---|---|
| [#6](https://github.com/Krak3nDev/marketplace/pull/6) | **Format** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649191233/job/142648471612)) | 7 | BLOCKED |
| [#7](https://github.com/Krak3nDev/marketplace/pull/7) | **Lint** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649200602/job/142648504060)) | 7 | BLOCKED |
| [#8](https://github.com/Krak3nDev/marketplace/pull/8) | **Types** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649207009/job/142648526770)) | 7 | BLOCKED |
| [#9](https://github.com/Krak3nDev/marketplace/pull/9) | **Architecture** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649212574/job/142648548085)) | 7 | BLOCKED |
| [#10](https://github.com/Krak3nDev/marketplace/pull/10) | **Tests** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649220082/job/142648578083)) | 7 | BLOCKED |
| [#11](https://github.com/Krak3nDev/marketplace/pull/11) | **Docker** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649227391/job/142648602869)) | 7 | BLOCKED |
| [#12](https://github.com/Krak3nDev/marketplace/pull/12) | **Commits** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46649234037/job/142648625020)) | 7 | BLOCKED |

The base `task4/ci-cd` was given the same 8 required checks as `main` for this
record (administrators not enforced there, so the coordinator can still push the branch); `main` itself is protected as
below. Green reference: PR [#4](https://github.com/Krak3nDev/marketplace/pull/4), all eight jobs pass.

**`Build` has no separate red run.** Every job installs the package (`uv sync`, an editable build of the project), so a
change that breaks `uv build` (e.g. a broken `pyproject.toml`) turns every job red, not `Build` alone. The `Build` job
itself is the last line for what an editable install does not exercise (sdist/wheel contents). Locally the lefthook
`build` step rejects such a commit (checked by the Task 1 review: broken `pyproject.toml` → rc 1).

## Branch protection of `main` (`gh api repos/Krak3nDev/marketplace/branches/main/protection`)
- required status checks: Format, Lint, Types, Architecture, Tests, Build, Docker, Commits
- pull request required: True (0 approvals: a solo project, the gate is the CI)
- enforced for administrators: True; force pushes: False; deletion: False

All demo PRs were closed and their branches deleted after this record; the runs stay available at the links.
