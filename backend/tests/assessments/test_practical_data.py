"""The practical tasks themselves (M11.6): the folders pass their check, there are at
least 3 (Python, SQL, a REST API), and each task's tests pass with its reference
solution, fail with its starting files, and count exactly `test_count` tests.

The tests run in a fresh copy of the template with this Python (our own code, never a
student's). No database, no network.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.assessments.practical import check_tasks, read_tasks


def test_the_task_folders_have_no_problems() -> None:
    assert check_tasks() == []


def test_the_most_requested_skills_have_a_task() -> None:
    assert {"python", "sql", "rest-api"} <= {t.skill_id for t in read_tasks()}


def run_tests(task_id: str, folder: Path, *, with_reference: bool) -> tuple[int, int]:
    task = next(t for t in read_tasks() if t.id == task_id)
    shutil.copytree(task.folder / "template", folder)
    if with_reference:
        for name in task.student_files:
            shutil.copy(task.folder / "reference" / name, folder / name)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
    )
    summary = done.stdout.strip().splitlines()[-1]
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", summary)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", summary)) else 0
    return passed, failed


@pytest.mark.parametrize("task_id", [t.id for t in read_tasks()])
def test_each_task_is_solvable_and_not_solved_yet(task_id: str, tmp_path: Path) -> None:
    task = next(t for t in read_tasks() if t.id == task_id)
    assert run_tests(task_id, tmp_path / "solved", with_reference=True) == (task.test_count, 0)
    passed, failed = run_tests(task_id, tmp_path / "start", with_reference=False)
    assert passed + failed == task.test_count and failed > 0
