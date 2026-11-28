"""The Conventional Commits rule used by the commit-msg hook and by CI (`scripts/check_commits.py`)."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.check_commits import MAX_SUBJECT, problem_with

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_commits.py"


@pytest.mark.parametrize(
    "subject",
    [
        "feat: add /version",
        "fix(auth): persist the sliding session expiry on read-only requests too",
        "ci(cd)!: deploy only after checks pass",
        "docs(ai): drop filler words",
        'Revert "feat: add /version"',
        "chore: " + "x" * (MAX_SUBJECT - len("chore: ")),
    ],
)
def test_conventional_subjects_pass(subject: str) -> None:
    assert problem_with(subject=subject) is None


@pytest.mark.parametrize(
    ("subject", "reason"),
    [
        ("fix", "not `type(scope): description`"),
        ("Init users (Pasha-Makarenko/Marketplace#2)", "not `type(scope): description`"),
        ("feature: add /version", "not `type(scope): description`"),
        ("feat:add /version", "not `type(scope): description`"),
        ("feat(): add /version", "not `type(scope): description`"),
        ("Feat: add /version", "not `type(scope): description`"),
        ("feat: ", "not `type(scope): description`"),
        ("fixup! feat: add /version", "not `type(scope): description`"),
        ("Merge some work", "not `type(scope): description`"),  # only a real merge is exempt, not its wording
        ("chore: " + "x" * (MAX_SUBJECT - len("chore: ") + 1), f"at most {MAX_SUBJECT}"),
    ],
)
def test_other_subjects_fail_and_say_why(subject: str, reason: str) -> None:
    problem = problem_with(subject=subject)
    assert problem is not None and reason in problem


def _run(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True)


def _git(*args: str, cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git("init", "-q", "-b", "main", cwd=tmp_path)
    _git("config", "user.email", "test@example.com", cwd=tmp_path)
    _git("config", "user.name", "Test", cwd=tmp_path)
    _git("config", "core.hooksPath", "/dev/null", cwd=tmp_path)  # a scratch repository: no hooks of its own
    _git("commit", "-q", "--allow-empty", "-m", "chore: start", cwd=tmp_path)
    return tmp_path


def test_a_range_fails_on_one_bad_commit_and_skips_merges(repo: Path) -> None:
    base = _git("rev-parse", "HEAD", cwd=repo)
    _git("checkout", "-q", "-b", "work", cwd=repo)
    _git("commit", "-q", "--allow-empty", "-m", "feat: good", cwd=repo)
    _git("checkout", "-q", "main", cwd=repo)
    _git("commit", "-q", "--allow-empty", "-m", "fix: on main", cwd=repo)
    _git("checkout", "-q", "work", cwd=repo)
    _git("merge", "-q", "--no-edit", "main", cwd=repo)  # "Merge branch 'main' into work": not checked
    assert _run("--range", f"{base}..HEAD", cwd=repo).returncode == 0

    _git("commit", "-q", "--allow-empty", "-m", "added stuff", cwd=repo)
    bad = _git("rev-parse", "--short", "HEAD", cwd=repo)
    result = _run("--range", f"{base}..HEAD", cwd=repo)
    assert result.returncode == 1
    assert f"{bad}: not `type(scope): description`" in result.stderr
    assert "1 of 3 commit(s)" in result.stderr


def test_the_hook_reads_the_subject_from_the_message_file(repo: Path) -> None:
    message = repo / "COMMIT_EDITMSG"
    message.write_text("# Please enter the commit message\n\nfeat: good\n\nbody\n", encoding="utf-8")
    assert _run("--file", str(message), cwd=repo).returncode == 0
    message.write_text("wip\n", encoding="utf-8")
    assert _run("--file", str(message), cwd=repo).returncode == 1


def test_an_exempted_commit_is_reported_but_not_counted(repo: Path, tmp_path: Path) -> None:
    base = _git("rev-parse", "HEAD", cwd=repo)
    _git("commit", "-q", "--allow-empty", "-m", "added stuff", cwd=repo)
    bad = _git("rev-parse", "HEAD", cwd=repo)
    listed = tmp_path / "exemptions.txt"
    listed.write_text(f"# published, never rewritten\n{bad} subject written before the rule\n", encoding="utf-8")
    result = _run("--range", f"{base}..HEAD", "--exemptions", str(listed), cwd=repo)
    assert result.returncode == 0, result.stderr
    assert f"exempted {bad[:7]}: subject written before the rule" in result.stdout
    assert "(1 exempted, listed above)" in result.stdout
    assert _run("--range", f"{base}..HEAD", "--exemptions", str(tmp_path / "none.txt"), cwd=repo).returncode == 1
