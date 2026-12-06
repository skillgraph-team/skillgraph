"""Practical tasks (M11.6, D-021): the task files, their check, and loading them.

One folder per task in `app/assessments/tasks/<id>/`:
- `task.json`: the skill it tests, the template repo students copy on GitHub, the files
  the student writes (`student_files`), how many tests the workflow must see pass,
  imports a solution may not use, an estimate in hours, and the title and statement in
  English and French.
- `template/`: exactly what the template repo holds: starting files, tests, and the
  workflow `.github/workflows/skillgraph-check.yml` that runs them on GitHub's machines.
- `reference/`: a correct solution (never shown), so a test proves the task is solvable.

    cd backend && uv run python -m app.assessments.practical            # check, then load
    cd backend && uv run python -m app.assessments.practical --check    # check only

Loading creates one `assessments` row of format `practical_task` per task (one task per
skill). The template's files are hashed here (`template_hashes`), with LF and CRLF line
endings both accepted, so a student's repo can be compared with them without asking
GitHub for the template (T-353).
"""

import argparse
import hashlib
import json
import sys
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assessment
from app.skills.taxonomy import read_taxonomy

TASKS_DIR = Path(__file__).resolve().parent / "tasks"
WORKFLOW = ".github/workflows/skillgraph-check.yml"


class TaskText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    statement: str = Field(min_length=1)


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    skill_id: str
    template_repo: str = Field(pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
    student_files: list[str] = Field(min_length=1)
    test_count: int = Field(ge=1)
    forbidden_imports: list[str]
    hours: int = Field(ge=1)
    en: TaskText
    fr: TaskText

    @property
    def folder(self) -> Path:
        return TASKS_DIR / self.id

    def text(self, language: str) -> TaskText:
        return self.fr if language == "fr" else self.en


@cache
def read_tasks() -> tuple[Task, ...]:
    return tuple(
        Task.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(TASKS_DIR.glob("*/task.json"))
    )


def task_for_skill(skill_id: str) -> Task | None:
    return next((t for t in read_tasks() if t.skill_id == skill_id), None)


def git_blob_sha(data: bytes) -> str:
    """The hash git (and GitHub's tree API) gives a file's content."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


@cache
def template_hashes(task_id: str) -> dict[str, frozenset[str]]:
    """Each template file's path → its accepted blob hashes (LF and CRLF line endings)."""
    folder = TASKS_DIR / task_id / "template"
    out: dict[str, frozenset[str]] = {}
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        lf = path.read_bytes().replace(b"\r\n", b"\n")
        out[path.relative_to(folder).as_posix()] = frozenset(
            {git_blob_sha(lf), git_blob_sha(lf.replace(b"\n", b"\r\n"))}
        )
    return out


def check_tasks(skill_ids: set[str] | None = None) -> list[str]:
    """Every problem in the task folders, one line each. Empty = OK."""
    if skill_ids is None:
        skill_ids = {row.id for row in read_taxonomy().skills}
    problems: list[str] = []
    seen_skills: set[str] = set()
    for path in sorted(TASKS_DIR.glob("*/task.json")):
        name = path.parent.name
        try:
            task = Task.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (ValidationError, ValueError) as error:
            problems.append(f"{name}: task.json is invalid: {error}")
            continue
        problems += [f"{name}: {p}" for p in _task_problems(task, name, skill_ids, seen_skills)]
        seen_skills.add(task.skill_id)
    return problems


def _task_problems(task: Task, name: str, skill_ids: set[str], seen: set[str]) -> list[str]:
    problems = []
    if task.id != name:
        problems.append(f"id {task.id!r} doesn't match the folder name")
    if task.skill_id not in skill_ids:
        problems.append(f"skill {task.skill_id!r} isn't in skills.csv")
    if task.skill_id in seen:
        problems.append(f"a second task for {task.skill_id!r} (one task per skill)")
    template, reference = task.folder / "template", task.folder / "reference"
    workflow = template / WORKFLOW
    if not workflow.is_file():
        problems.append(f"template has no {WORKFLOW}")
    elif f"tests == {task.test_count}" not in workflow.read_text(encoding="utf-8"):
        problems.append(f"the workflow doesn't require exactly {task.test_count} tests")
    if not (template / "tests").is_dir():
        problems.append("template has no tests/ folder")
    for student_file in task.student_files:
        if not (template / student_file).is_file():
            problems.append(f"template has no starting {student_file}")
        if not (reference / student_file).is_file():
            problems.append(f"reference has no {student_file}")
    return problems


def load_tasks(session: Session) -> int:
    """One `practical_task` assessment per task's skill. Returns how many tasks."""
    existing = {
        a.skill_id
        for a in session.scalars(select(Assessment).where(Assessment.format == "practical_task"))
    }
    for task in read_tasks():
        if task.skill_id not in existing:
            session.add(Assessment(skill_id=task.skill_id, format="practical_task"))
    session.flush()
    return len(read_tasks())


def main() -> None:
    parser = argparse.ArgumentParser(description="Check and load the practical tasks.")
    parser.add_argument("--check", action="store_true", help="only check the task folders")
    args = parser.parse_args()
    problems = check_tasks()
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(f"{len(problems)} problem(s): nothing loaded")
    if args.check:
        print("practical tasks OK")
        return
    from app.db.session import SessionLocal  # here, so --check needs no database

    with SessionLocal() as session:
        count = load_tasks(session)
        session.commit()
    print(f"practical tasks: {count}")


if __name__ == "__main__":
    main()
