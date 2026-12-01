# 0013 — CI on GitHub Actions, one job per gate, our own Conventional Commits check

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 4: CI checks style, lint, build, tests and conventional commits, and a merge is blocked without green CI
(`tasks/task4/spec.md`). The repository already had a GitHub Actions workflow (Ruff → Mypy → Pytest, Build) with
`needs` chains, and lefthook `pre-commit` locally (`adr/0003`). Nothing checked commit messages.

## Decision Drivers
- The repository lives on GitHub and already has the workflow and the `python-env` composite action (uv, lockfile);
  the hosting reads GitHub checks to decide when to deploy (`adr/0014`).
- A required status check is a job name: one stable name per gate shows which gate is red.
- The same commit-message rule locally (hook) and in CI, with no second toolchain (the project is Python + uv only).
- The rule must let merge commits through: history is merged, never rewritten.

## Considered Options
CI platform: GitHub Actions only — it is already in use, free for a public repository, and nothing else was looked at.

Job layout:
- **One job with all steps / chained jobs (`needs`)** (before) — pros: fewer runner minutes. Cons: the first red step
  hides the rest; a chained job is *skipped* when its parent fails, and a skipped required check counts as passed.
- **One independent job per gate** — pros: every violation has its own red check; parallel. Cons: each job sets up
  Python + uv again (~20 s, cached).

Commit-message check:
- **commitlint** (Node) — pros: the reference implementation, rich config. Cons: Node and `package.json` in a Python
  project just for this; the lefthook hook would need `npx`.
- **A marketplace action** (e.g. `amannn/action-semantic-pull-request`) — pros: no code of ours. Cons: checks the PR
  title, not every commit; nothing for the local hook; a third-party action gets the repository token.
- **`scripts/check_commits.py`** (stdlib, ~100 lines, tested in `tests/ci`) — pros: one rule for `commit-msg`
  (`--file`) and CI (`--range base..head`); merges skipped; no dependency. Cons: ours to maintain; only the subject
  line is checked (no footer/`BREAKING CHANGE` rules).

## Decision
Chosen: GitHub Actions with one independent job per gate and our own stdlib commit-message script, because each
violation then gets its own red required check and the same rule runs in the hook and in CI without a second toolchain.

## Consequences
- Jobs `Format`, `Lint`, `Types`, `Architecture`, `Tests`, `Build`, `Docker`, `Commits`, all required on `main`.
- More runner minutes per push (8 jobs); free for a public repository.
- `Commits` runs on pull requests only; on a push to `main` it is skipped, which GitHub and Render count as passed.
- Old imported commits (`fix`, `Init users …`) are not conventional; they are already in `main`, so no PR range
  contains them. Two later, already published commits on the task branches break the rule (`bfb0984`: a 103-character
  subject; `9f1d3fc`: a regular commit titled "Merge …"). History is not rewritten; they are listed in
  `scripts/commit-exemptions.txt` with the reason, and the check reports them as exempted instead of failing. In CI the list is read from the PR's base, so a PR
  cannot exempt its own commit; only where the base has no list yet (the first merge into `main`) is the PR's own
  list used, with a warning annotation for the reviewer.
- A contributor without `make hooks` can still push a bad commit; CI is what stops it (`scripts/ci-break-demo.sh`).
