# Task 4 evidence: CI really fails on violations, and a red check blocks the merge

Produced on 2026-11-28 with `scripts/ci-break-demo.sh --push task4/ci-cd`: seven throwaway branches, each breaking
exactly **one** gate in a fresh clone without git hooks (the contributor CI has to stop). Each opened a draft PR into
`task4/ci-cd`; the CI run of every PR is red on exactly that job and green on the other seven. Merge state read with
`gh pr view <n> --json mergeStateStatus` while the base required the same checks as `main`.

| PR | Branch | Red job (run) | Green jobs | Merge state |
|---|---|---|---|---|
| [#5](https://github.com/Krak3nDev/marketplace/pull/5) | `demo/ci-red-format` | **Format** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184171641/job/141100223246)) | 7 | BLOCKED |
| [#6](https://github.com/Krak3nDev/marketplace/pull/6) | `demo/ci-red-lint` | **Lint** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184176534/job/141100238219)) | 7 | BLOCKED |
| [#7](https://github.com/Krak3nDev/marketplace/pull/7) | `demo/ci-red-types` | **Types** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184179537/job/141100248027)) | 7 | BLOCKED |
| [#8](https://github.com/Krak3nDev/marketplace/pull/8) | `demo/ci-red-architecture` | **Architecture** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184183025/job/141100258394)) | 7 | BLOCKED |
| [#9](https://github.com/Krak3nDev/marketplace/pull/9) | `demo/ci-red-tests` | **Tests** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184186725/job/141100270028)) | 7 | BLOCKED |
| [#10](https://github.com/Krak3nDev/marketplace/pull/10) | `demo/ci-red-docker` | **Docker** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184191143/job/141100283813)) | 7 | BLOCKED |
| [#11](https://github.com/Krak3nDev/marketplace/pull/11) | `demo/ci-red-commits` | **Commits** ✗ ([run](https://github.com/Krak3nDev/marketplace/actions/runs/46184194879/job/141100294509)) | 7 | BLOCKED |

Green reference: PR [#4](https://github.com/Krak3nDev/marketplace/pull/4) (`task4/ci-cd` itself), all eight jobs pass.

## Branch protection of `main` (`gh api repos/Krak3nDev/marketplace/branches/main/protection`)
- required status checks: Format, Lint, Types, Architecture, Tests, Build, Docker, Commits
- pull request required: True (0 approvals: a solo project, the gate is the CI)
- enforced for administrators: True; force pushes: False; deletion: False

The demo PRs were closed and their branches deleted after this record; the runs stay available at the links.
