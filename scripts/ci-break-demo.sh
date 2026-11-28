#!/usr/bin/env bash
# Audit evidence for Task 4: CI really fails on violations. Creates one throwaway branch per violation, each with
# exactly ONE broken gate, so each PR shows one red check (and "merging is blocked") while the rest stay green.
#
#   scripts/ci-break-demo.sh [--push] [BASE]     # BASE: the branch the PRs target (default: main)
#
# It works in a fresh clone in a temp directory with no git hooks installed: that is the contributor the CI has to
# stop (no `make hooks`), and nothing in your own clone is touched or bypassed. Without --push it only builds the
# branches and checks locally that each one fails its gate; with --push it pushes them to origin and prints the
# `gh pr create` commands. Afterwards close the PRs and delete the branches (printed at the end).
set -euo pipefail

PUSH=0
if [[ "${1:-}" == "--push" ]]; then PUSH=1; shift; fi
BASE="${1:-main}"
ORIGIN="${ORIGIN:-$(git remote get-url origin)}"  # ORIGIN=<path> for a dry run on a local clone
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

git clone --quiet --branch "$BASE" "$ORIGIN" "$WORK/repo"
cd "$WORK/repo"
git config core.hooksPath /dev/null  # a clone without lefthook, on purpose (see above)
uv sync --quiet --locked

BRANCHES=()

# make_case <name> <expected red CI job> <commit subject> <local command that must fail> -- <change...>
make_case() {
  local name="$1" job="$2" subject="$3" check="$4"
  shift 5
  local branch="demo/ci-red-$name"
  git checkout --quiet -B "$branch" "origin/$BASE"
  if ! bash -c "$check" >/dev/null 2>&1; then
    echo "FAIL  '$check' already fails on $BASE: fix $BASE first" >&2
    exit 1
  fi
  "$@"
  git add -A
  git commit --quiet -m "$subject" -m "CI audit: this branch must turn the $job check red. Do not merge."
  if bash -c "$check" >/dev/null 2>&1; then
    echo "FAIL  $branch: '$check' passed locally, the violation is not caught" >&2
    exit 1
  fi
  # one violation per branch: every other gate (but Docker, which CI builds) must stay green
  local gate
  for gate in "${OTHER_GATES[@]}"; do
    [[ "$gate" == "$check" ]] && continue
    if ! bash -c "$gate" >/dev/null 2>&1; then
      echo "FAIL  $branch: '$gate' fails too; the branch must break one gate only" >&2
      exit 1
    fi
  done
  echo "ok    $branch  ->  red: $job  (locally: '$check' fails, the other gates pass)"
  BRANCHES+=("$branch|$job")
}

TESTS_GATE="uv run pytest -q --ignore=tests/architecture"  # the Tests job (PostgreSQL via testcontainers)
OTHER_GATES=(
  "uv run ruff format --check ."
  "uv run ruff check ."
  "uv run mypy src tests"
  "uv run pytest -q tests/architecture"
  "python3 scripts/check_commits.py --range origin/$BASE..HEAD"
  "$TESTS_GATE"
)

write() { mkdir -p "$(dirname "$1")"; printf '%s\n' "$2" >"$1"; }

make_case format Format "style: demo of unformatted code" "uv run ruff format --check ." -- \
  write src/marketplace/ci_demo.py 'LIMITS  =  {"a":1,   "b" :2}'

make_case lint Lint "refactor: demo of an unused import" "uv run ruff check ." -- \
  write src/marketplace/ci_demo.py $'import os\n\nLIMITS = {"a": 1}'

make_case types Types "feat: demo of a type error" "uv run mypy src tests" -- \
  write src/marketplace/ci_demo.py $'def limit() -> int:\n    return "one"'

make_case architecture Architecture "feat: demo of presentation importing infrastructure" \
  "uv run pytest -q tests/architecture" -- \
  write src/marketplace/presentation/web/ci_demo.py $'from marketplace.infrastructure.config import DbConfig\n\n__all__ = ["DbConfig"]'

make_case tests Tests "fix(config): demo of a regression a test catches" \
  "$TESTS_GATE" -- \
  sed -i.bak 's/port=url.port or 5432,/port=url.port or 5433,/' src/marketplace/infrastructure/config.py
rm -f src/marketplace/infrastructure/config.py.bak

# locally: the image's CMD (read from the Dockerfile) must at least parse; CI builds and starts the real image
IMAGE_CMD_PARSES='uv run python -c "import json, re, subprocess, sys
cmd = json.loads(re.search(r\"^CMD (.+)$\", open(\"Dockerfile\").read(), re.M).group(1))
sys.exit(subprocess.call([*cmd, \"--help\"]))"'
make_case docker Docker "build: demo of an image that does not start" "$IMAGE_CMD_PARSES" -- \
  sed -i.bak 's/CMD \["marketplace", "start"\]/CMD ["marketplace", "strat"]/' Dockerfile
rm -f Dockerfile.bak

make_case commits Commits "added a note" "python3 scripts/check_commits.py --range origin/$BASE..HEAD" -- \
  write docs/ci-demo.md 'CI audit: the commit subject of this branch is not a Conventional Commit.'

echo
if [[ "$PUSH" == 0 ]]; then
  echo "Dry run: ${#BRANCHES[@]} branches built and checked in $WORK (removed on exit). Re-run with --push."
  exit 0
fi

for entry in "${BRANCHES[@]}"; do
  branch="${entry%%|*}"
  git push --quiet origin "$branch"
done
echo "Pushed. Open the PRs (one red check each, merge blocked), save the run links / screenshots in docs/evidence:"
for entry in "${BRANCHES[@]}"; do
  branch="${entry%%|*}" job="${entry##*|}"
  echo "  gh pr create --draft --base $BASE --head $branch --title \"CI audit: $job must be red\" --body \"Do not merge.\""
done
echo "Clean up afterwards:"
for entry in "${BRANCHES[@]}"; do
  echo "  gh pr close ${entry%%|*} --delete-branch"
done
