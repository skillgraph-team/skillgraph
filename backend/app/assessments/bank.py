"""The quiz question bank (M11.3): reads the files in app/assessments/data/ (format in its
README), checks them, and loads them into the `assessments` / `assessment_questions`
tables (M11.4).

    cd backend && uv run python -m app.assessments.bank            # check, then load
    cd backend && uv run python -m app.assessments.bank --check    # check only, no database

The check (`check_bank`) lists every problem: a missing English or French version, a
missing or impossible answer key, a duplicate question, a skill not on the skill list,
or too few questions to draw a quiz. `tests/assessments/test_bank_data.py` runs it on
the real files, so a broken file fails the tests.

Loading is safe to repeat. Each question's database id is derived from its `id` in the
file (UUID v5, T-334), so a question edited in its file is updated in place, and attempts
that drew it keep pointing at it. A question removed from its file is deleted, unless an
attempt drew it: then `QuestionInUseError` is raised before anything changes (the
database would refuse anyway). Like the services, `load_bank` flushes but never commits.
"""

import argparse
import json
import re
import sys
import uuid
from collections import Counter
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessments.rules import QUIZ_DRAW
from app.db.models import Assessment, AssessmentAnswer, AssessmentQuestion
from app.db.values import QuestionDifficulty
from app.skills.taxonomy import read_taxonomy

DATA_DIR = Path(__file__).resolve().parent / "data"
MIN_QUESTIONS = 8
"""Questions per skill (the slice's minimum; a quiz draws 6)."""

ID_NAMESPACE = uuid.UUID("5d6f1c0e-7a2b-4c1e-9f3a-11a5e5e5b0a1")
"""Fixed namespace for the question ids' UUID v5. Never change it: every question's
database id would change and attempts would lose their questions."""

_QUESTION_ID = re.compile(r"^[a-z0-9][a-z0-9.+#_-]*-\d{3}$")

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Version(BaseModel):
    """A question in one language."""

    model_config = ConfigDict(extra="forbid")

    prompt: Text
    options: list[Text]
    explanation: Text


class BankQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    difficulty: QuestionDifficulty
    answer: int
    en: Version
    fr: Version


class BankFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str
    questions: list[BankQuestion]


class QuestionInUseError(Exception):
    """Questions removed from the files that attempts drew, so they can't be deleted.
    Raised by the command, never sent by the API, so it has no error code."""

    def __init__(self, question_ids: list[str]) -> None:
        super().__init__(f"still used by attempts: {', '.join(question_ids)}")
        self.question_ids = question_ids


def question_uuid(question_id: str) -> uuid.UUID:
    return uuid.uuid5(ID_NAMESPACE, question_id)


# --- reading and checking ----------------------------------------------------


def read_file(path: Path) -> BankFile:
    return BankFile.model_validate(json.loads(path.read_text(encoding="utf-8")))


def read_bank(data_dir: Path = DATA_DIR) -> list[BankFile]:
    """Every file, read and validated (raises on the first bad file; use check_bank to see
    all problems)."""
    return [read_file(path) for path in sorted(data_dir.glob("*.json"))]


def check_bank(data_dir: Path = DATA_DIR, skill_ids: set[str] | None = None) -> list[str]:
    """Every problem in the bank, one line each, starting with the file name. Empty = OK."""
    if skill_ids is None:
        skill_ids = {row.id for row in read_taxonomy().skills}
    problems: list[str] = []
    seen_ids: Counter[str] = Counter()
    for path in sorted(data_dir.glob("*.json")):
        try:
            bank = read_file(path)
        except (ValidationError, json.JSONDecodeError) as error:
            problems.append(f"{path.name}: {_short(error)}")
            continue
        problems += [f"{path.name}: {p}" for p in _check_file(path.stem, bank, skill_ids)]
        seen_ids.update(question.id for question in bank.questions)
    problems += [f"question id used twice: {qid}" for qid, n in seen_ids.items() if n > 1]
    return problems


def _check_file(stem: str, bank: BankFile, skill_ids: set[str]) -> list[str]:
    problems: list[str] = []
    if bank.skill_id != stem:
        problems.append(f"skill_id {bank.skill_id!r} doesn't match the file name")
    if bank.skill_id not in skill_ids:
        problems.append(f"skill {bank.skill_id!r} isn't in skills.csv")
    if len(bank.questions) < MIN_QUESTIONS:
        problems.append(f"{len(bank.questions)} questions, at least {MIN_QUESTIONS} needed")
    levels: Counter[str] = Counter(question.difficulty for question in bank.questions)
    for level, needed in QUIZ_DRAW.items():
        if levels[level] < needed:
            problems.append(f"{levels[level]} {level} questions, at least {needed} needed")
    prompts: dict[str, Counter[str]] = {"en": Counter(), "fr": Counter()}
    for question in bank.questions:
        problems += [f"{question.id}: {p}" for p in _check_question(bank.skill_id, question)]
        prompts["en"][_normalized(question.en.prompt)] += 1
        prompts["fr"][_normalized(question.fr.prompt)] += 1
    for language, counts in prompts.items():
        problems += [
            f"duplicate {language} question: {prompt[:60]!r}"
            for prompt, n in counts.items()
            if n > 1
        ]
    return problems


def _check_question(skill_id: str, question: BankQuestion) -> list[str]:
    problems: list[str] = []
    if not _QUESTION_ID.match(question.id) or not question.id.startswith(f"{skill_id}-"):
        problems.append(f"id should look like '{skill_id}-001'")
    return problems + content_problems(question.en, question.fr, question.answer)


MULTI_ANSWER = re.compile(
    r"\b(all|none|both) of (the )?(above|these|them)\b|\b(tout|toutes|aucune|aucun) "
    r"(de |des )?(ce qui précède|ces réponses|les réponses ci-dessus)\b",
    re.IGNORECASE,
)
"""Options like "All of the above" make more than one option right (or none)."""


def content_problems(en: Version, fr: Version, answer: int) -> list[str]:
    """The rules a question's content follows, whoever wrote it (bank files and Assessment
    Agent drafts, M11.9): both languages, 2-6 distinct options in the same number, exactly
    one right option (a valid `answer`, no "all of the above"), a translated explanation."""
    problems: list[str] = []
    for language, version in (("en", en), ("fr", fr)):
        if not 2 <= len(version.options) <= 6:
            problems.append(f"{language}: {len(version.options)} options, 2 to 6 allowed")
        if len({_normalized(option) for option in version.options}) != len(version.options):
            problems.append(f"{language}: two options are the same")
        if any(MULTI_ANSWER.search(option) for option in version.options):
            problems.append(
                f"{language}: an option like 'all of the above' (one right answer only)"
            )
    if len(en.options) != len(fr.options):
        problems.append("en and fr have a different number of options")
    if not 0 <= answer < len(en.options):
        problems.append(f"answer {answer} isn't one of the options (0-based)")
    if _normalized(en.explanation) == _normalized(fr.explanation):
        problems.append("the French explanation isn't translated")
    return problems


def _normalized(text: str) -> str:
    return " ".join(text.lower().split())


def _short(error: Exception) -> str:
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        return f"{error.error_count()} format error(s), first at {where}: {first['msg']}"
    return f"not valid JSON: {error}"


# --- loading -----------------------------------------------------------------


def load_bank(session: Session, banks: list[BankFile] | None = None) -> tuple[int, int, int]:
    """Make the database match the files. Returns (quizzes, questions, removed)."""
    banks = banks if banks is not None else read_bank()
    quizzes = {
        a.skill_id: a
        for a in session.scalars(select(Assessment).where(Assessment.format == "quiz"))
    }
    for bank in banks:
        if bank.skill_id not in quizzes:
            quiz = Assessment(skill_id=bank.skill_id, format="quiz")
            session.add(quiz)
            quizzes[bank.skill_id] = quiz
    session.flush()

    wanted = {
        question_uuid(q.id): (quizzes[bank.skill_id], q) for bank in banks for q in bank.questions
    }
    quiz_ids = [quiz.id for quiz in quizzes.values()]
    existing = {
        q.id: q
        for q in session.scalars(
            select(AssessmentQuestion).where(
                AssessmentQuestion.assessment_id.in_(quiz_ids),
                AssessmentQuestion.origin == "bank",  # agent drafts aren't the files' (M11.9)
            )
        )
    }
    removed = sorted(set(existing) - set(wanted))
    used = sorted(
        str(qid)
        for qid in session.scalars(
            select(AssessmentAnswer.question_id)
            .where(AssessmentAnswer.question_id.in_(removed))
            .distinct()
        )
    )
    if used:
        raise QuestionInUseError(used)
    for qid in removed:
        session.delete(existing[qid])
    for qid, (quiz, question) in wanted.items():
        row = existing.get(qid) or AssessmentQuestion(id=qid)
        row.assessment_id = quiz.id
        row.difficulty = question.difficulty
        row.prompt_en, row.prompt_fr = question.en.prompt, question.fr.prompt
        row.options_en, row.options_fr = question.en.options, question.fr.options
        row.correct_option = question.answer
        row.explanation_en, row.explanation_fr = question.en.explanation, question.fr.explanation
        session.add(row)
    session.flush()
    return len(banks), len(wanted), len(removed)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check and load the quiz question bank.")
    parser.add_argument("--check", action="store_true", help="only check the files")
    args = parser.parse_args()
    problems = check_bank()
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(f"{len(problems)} problem(s): nothing loaded")
    if args.check:
        print("question bank OK")
        return
    from app.db.session import SessionLocal  # here, so --check needs no database

    with SessionLocal() as session:
        quizzes, questions, removed = load_bank(session)
        session.commit()
    print(f"quizzes: {quizzes}, questions: {questions}, removed: {removed}")


if __name__ == "__main__":
    main()
