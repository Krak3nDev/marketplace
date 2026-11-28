"""Conventional Commits check: one rule for the local `commit-msg` hook (lefthook) and for CI.

    python scripts/check_commits.py --file .git/COMMIT_EDITMSG   # the message being committed
    python scripts/check_commits.py --range BASE..HEAD           # every non-merge commit of a pull request

Only the subject line is checked: `type(scope)!: description`, at most 100 characters. Merge commits are not checked
(a merge in progress for the hook, `--no-merges` for a range) and `Revert "…"` written by `git revert` passes, so
merging stays possible without rewriting history. Commits listed in `scripts/commit-exemptions.txt` (full SHA and
reason) are reported but not counted: published history is never rewritten. Standard library only.
"""

import argparse
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

__all__ = ["TYPES", "Problem", "main", "problem_with"]

TYPES: Final = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")
MAX_SUBJECT: Final = 100
SUBJECT: Final = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9][a-z0-9/._-]*\))?!?: \S.*$")
WRITTEN_BY_GIT: Final = re.compile(r'^Revert ".+"$')


@dataclass(frozen=True, slots=True)
class Problem:
    commit: str
    subject: str
    reason: str

    def __str__(self) -> str:
        return f"{self.commit}: {self.reason}\n    {self.subject!r}"


def problem_with(*, subject: str) -> str | None:
    """Why the subject is not a conventional commit, or None if it is."""
    if WRITTEN_BY_GIT.match(subject):
        return None
    if not SUBJECT.match(subject):
        return f"not `type(scope): description`, type one of {', '.join(TYPES)}"
    if len(subject) > MAX_SUBJECT:
        return f"subject is {len(subject)} characters, at most {MAX_SUBJECT}"
    return None


def _subject_of(message: str) -> str:
    """The first line that is not a comment (git strips `#` lines from the message it records)."""
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line.rstrip()
    return ""


def _merging() -> bool:
    merge_head = subprocess.run(
        ["git", "rev-parse", "--git-path", "MERGE_HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
    return Path(merge_head).exists()


EXEMPTIONS: Final = Path(__file__).with_name("commit-exemptions.txt")


def exemptions(path: Path = EXEMPTIONS) -> dict[str, str]:
    """Full SHA -> reason, from the exemptions file (lines starting with `#` are comments)."""
    if not path.exists():
        return {}
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            sha, _, reason = line.strip().partition(" ")
            result[sha] = reason
    return result


def _commits(revision_range: str) -> Iterable[tuple[str, str]]:
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%H%x00%s", revision_range],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    for line in log.splitlines():
        sha, _, subject = line.partition("\x00")
        yield sha, subject


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", help="commit message file (the commit-msg hook argument)")
    source.add_argument("--range", dest="revision_range", help="git revision range, e.g. origin/main..HEAD")
    parser.add_argument("--exemptions", type=Path, default=EXEMPTIONS, help="file of `<full sha> <reason>` lines")
    args = parser.parse_args(argv)

    if args.file:
        if _merging():
            print("merge commit: not checked")
            return 0
        commits = [("this commit", _subject_of(Path(args.file).read_text(encoding="utf-8")))]
    else:
        commits = list(_commits(args.revision_range))

    exempt = exemptions(args.exemptions)
    for sha, _ in commits:
        if sha in exempt:
            print(f"exempted {sha[:7]}: {exempt[sha]}")
    problems = [
        Problem(commit=sha[:7] if len(sha) == 40 else sha, subject=subject, reason=reason)
        for sha, subject in commits
        if sha not in exempt and (reason := problem_with(subject=subject)) is not None
    ]
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(f"\n{len(problems)} of {len(commits)} commit(s) are not Conventional Commits", file=sys.stderr)
        return 1
    skipped = sum(sha in exempt for sha, _ in commits)
    note = f" ({skipped} exempted, listed above)" if skipped else ""
    print(f"{len(commits)} commit(s) checked: all are Conventional Commits{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
