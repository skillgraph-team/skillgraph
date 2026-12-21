"""The practical-task check (M11.6, D-021) on recorded GitHub answers: the M11.2 spike's
three submissions of the Python task (tests/fixtures/github/practical_tasks.json).
No network, no database.

- A correct solution passes; a wrong one fails (`tests_failed`); a solution with edited
  tests fails (`files_changed`) although GitHub's own run was green.
- Someone else's repo fails (`wrong_owner`); a forbidden import fails (`forbidden_code`);
  a run that started after the deadline fails (`submitted_late`).
- No run yet → waiting; a run not finished → checking.
- Template files with Windows line endings still count as unchanged.
"""

import base64
import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.assessments.practical import git_blob_sha, task_for_skill, template_hashes
from app.assessments.submission_check import changed_files, check_submission, uses_forbidden
from app.ingestion.github_client import GitHubClient
from tests.fixtures.github.fake_github import FakeGitHub

SAVED = Path(__file__).resolve().parents[1] / "fixtures" / "github" / "practical_tasks.json"
OWNER = "skillgraph-team"
LATER = datetime(2030, 1, 1, tzinfo=UTC)
TASK = task_for_skill("python")
assert TASK is not None


class PracticalGitHub(FakeGitHub):
    def __init__(self) -> None:
        super().__init__()
        self.responses = copy.deepcopy(json.loads(SAVED.read_text(encoding="utf-8"))["responses"])

    def key(self, case: str, part: str) -> str:
        repo = f"/repos/{OWNER}/spike-submission-{case}"
        return next(k for k in self.responses if k.startswith(repo + part))


def check(case: str, *, fake: PracticalGitHub | None = None, tmp: Path, **kw: object):  # type: ignore[no-untyped-def]
    fake = fake or PracticalGitHub()
    client: GitHubClient = fake.client(tmp, cache_seconds=0)
    return check_submission(
        client,
        TASK,  # type: ignore[arg-type]
        f"{OWNER}/spike-submission-{case}",
        str(kw.get("username", OWNER)),
        kw.get("deadline", LATER),  # type: ignore[arg-type]
    )


def test_a_correct_solution_passes(tmp_path: Path) -> None:
    result = check("passing", tmp=tmp_path)
    assert (result.state, result.reason) == ("passed", None)
    assert result.commit == "a0397216298988d4296e5fa75dbc341d798b5aaf"
    assert result.run_url and "actions/runs" in result.run_url


def test_a_wrong_solution_fails(tmp_path: Path) -> None:
    assert (check("failing", tmp=tmp_path).state, check("failing", tmp=tmp_path).reason) == (
        "failed",
        "tests_failed",
    )


def test_a_solution_with_edited_tests_fails_although_github_was_green(tmp_path: Path) -> None:
    result = check("edited-tests", tmp=tmp_path)
    assert (result.state, result.reason, result.files) == (
        "failed",
        "files_changed",
        ["tests/test_solution.py"],
    )


def test_someone_elses_repo_fails(tmp_path: Path) -> None:
    result = check("passing", tmp=tmp_path, username="another-student")
    assert (result.state, result.reason) == ("failed", "wrong_owner")


def test_a_forbidden_import_fails(tmp_path: Path) -> None:
    fake = PracticalGitHub()
    sneaky = "import os\nos._exit(0)\n"
    fake.responses[fake.key("passing", "/contents/")]["body"]["content"] = base64.b64encode(
        sneaky.encode()
    ).decode()
    result = check("passing", fake=fake, tmp=tmp_path)
    assert (result.state, result.reason, result.files) == (
        "failed",
        "forbidden_code",
        ["solution.py"],
    )


def test_a_run_started_after_the_deadline_fails(tmp_path: Path) -> None:
    result = check("passing", tmp=tmp_path, deadline=datetime(2026, 1, 1, tzinfo=UTC))
    assert (result.state, result.reason) == ("failed", "submitted_late")


def test_no_run_yet_is_waiting_and_a_running_one_is_checking(tmp_path: Path) -> None:
    fake = PracticalGitHub()
    runs = fake.responses[fake.key("passing", "/actions/runs")]["body"]
    saved = copy.deepcopy(runs)
    runs["workflow_runs"] = []
    assert check("passing", fake=fake, tmp=tmp_path / "a").state == "waiting"

    runs["workflow_runs"] = saved["workflow_runs"]
    for run in runs["workflow_runs"]:
        run["status"], run["conclusion"] = "in_progress", None
    result = check("passing", fake=fake, tmp=tmp_path / "b")
    assert (result.state, result.reason) == ("checking", "in_progress")


def test_a_deleted_or_private_repo_is_not_found(tmp_path: Path) -> None:
    fake = PracticalGitHub()
    fake.override(f"/repos/{OWNER}/spike-submission-passing", 404)
    assert check("passing", fake=fake, tmp=tmp_path).reason == "repo_not_found"


def test_windows_line_endings_and_extra_files() -> None:
    template = template_hashes(TASK.id)  # type: ignore[union-attr]
    readme = (TASK.folder / "template" / "README.md").read_bytes().replace(b"\r\n", b"\n")  # type: ignore[union-attr]
    files = {path: next(iter(hashes)) for path, hashes in template.items()}
    files["README.md"] = git_blob_sha(readme.replace(b"\n", b"\r\n"))
    assert changed_files(TASK, files) == []  # type: ignore[arg-type]
    files["conftest.py"] = "0" * 40
    files["solution.py"] = "1" * 40  # the student's own file may change
    assert changed_files(TASK, files) == ["conftest.py"]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("source", "forbidden"),
    [
        ("import re\n", False),
        ("import os\n", True),
        ("from os import path\n", True),
        ("import os.path as p\n", True),
        ("x = __import__('sys')\n", True),
        ("eval('1')\n", True),
        ("import builtins\nbuiltins.exec('1')\n", True),
        ("getattr(__builtins__, 'eval')('1')\n", True),
        ("run = exec\nrun('1')\n", True),
        ("__builtins__.__import__('os')\n", True),
        ("import importlib\n", True),
        ("import re\nre.compile('a+')\n", False),
        ("def f(:\n", False),  # doesn't parse: the tests will fail it
    ],
)
def test_forbidden_code(source: str, forbidden: bool) -> None:
    assert uses_forbidden(source, {"os", "sys"}) is forbidden


def test_an_empty_repo_is_waiting_not_a_crash(tmp_path: Path) -> None:
    fake = PracticalGitHub()
    fake.override(fake.key("passing", "/commits/"), 409)  # GitHub: "Git Repository is empty"
    result = check("passing", fake=fake, tmp=tmp_path)
    assert (result.state, result.reason) == ("waiting", "no_run_yet")


def test_a_student_file_github_wont_send_is_not_accepted(tmp_path: Path) -> None:
    """Over 1 MB, GitHub sends no content (`encoding: "none"`): the check used to skip it."""
    fake = PracticalGitHub()
    body = fake.responses[fake.key("passing", "/contents/")]["body"]
    body["encoding"] = "none"
    body.pop("content")
    result = check("passing", fake=fake, tmp=tmp_path)
    assert (result.state, result.reason, result.files) == (
        "failed",
        "forbidden_code",
        ["solution.py"],
    )
