"""Tests for the question bank's check and loader (M11.3), on small made-up files.

- The check finds a missing French version, a missing or impossible answer key, a
  duplicate question, a wrong skill, too few questions, an untranslated explanation.
- Loading creates the quiz and its questions, is safe to repeat, updates in place, and
  refuses to delete a question an attempt drew. Loader tests need the test database.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.assessments.bank import (
    QuestionInUseError,
    check_bank,
    load_bank,
    question_uuid,
    read_bank,
)
from app.db.models import Assessment, AssessmentQuestion
from tests.db import factories as f

SKILLS = {"demo"}


def question(n: int, difficulty: str = "easy", **changes: Any) -> dict[str, Any]:
    q: dict[str, Any] = {
        "id": f"demo-{n:03d}",
        "difficulty": difficulty,
        "answer": n % 3,
        "en": {
            "prompt": f"English question {n}?",
            "options": ["one", "two", "three"],
            "explanation": f"English explanation {n}.",
        },
        "fr": {
            "prompt": f"Question française {n} ?",
            "options": ["un", "deux", "trois"],
            "explanation": f"Explication française {n}.",
        },
    }
    return q | changes


def good_questions() -> list[dict[str, Any]]:
    levels = ["easy"] * 3 + ["medium"] * 3 + ["hard"] * 3
    return [question(n, level) for n, level in enumerate(levels, start=1)]


def write(folder: Path, questions: list[dict[str, Any]], skill_id: str = "demo") -> Path:
    folder.mkdir(exist_ok=True)
    (folder / f"{skill_id}.json").write_text(
        json.dumps({"skill_id": skill_id, "questions": questions}), encoding="utf-8"
    )
    return folder


def problems_with(tmp_path: Path, questions: list[dict[str, Any]]) -> list[str]:
    return check_bank(write(tmp_path, questions), SKILLS)


# --- the check ---------------------------------------------------------------


def test_a_good_file_has_no_problems(tmp_path: Path) -> None:
    assert problems_with(tmp_path, good_questions()) == []


def test_a_missing_french_version_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    del questions[0]["fr"]

    [problem] = problems_with(tmp_path, questions)

    assert problem.startswith("demo.json:") and "fr" in problem


def test_a_missing_answer_key_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    del questions[4]["answer"]

    [problem] = problems_with(tmp_path, questions)

    assert "answer" in problem


def test_an_answer_that_isnt_an_option_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    questions[2]["answer"] = 3

    assert problems_with(tmp_path, questions) == [
        "demo.json: demo-003: answer 3 isn't one of the options (0-based)"
    ]


def test_a_duplicate_question_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    copy = question(10, "hard")
    copy["en"] = dict(questions[0]["en"])
    copy["en"]["prompt"] = "  ENGLISH question 1?"  # same text, other case and spacing
    questions.append(copy)

    [problem] = problems_with(tmp_path, questions)

    assert "duplicate en question" in problem


def test_a_question_id_used_twice_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    questions.append(question(1, "hard", en=question(11)["en"], fr=question(11)["fr"]))

    assert "question id used twice: demo-001" in problems_with(tmp_path, questions)


def test_too_few_questions_or_levels_are_found(tmp_path: Path) -> None:
    questions = [q for q in good_questions() if q["difficulty"] != "hard"]

    problems = problems_with(tmp_path, questions)

    assert "demo.json: 6 questions, at least 8 needed" in problems
    assert "demo.json: 0 hard questions, at least 2 needed" in problems


def test_options_must_match_across_languages(tmp_path: Path) -> None:
    questions = good_questions()
    questions[0]["fr"]["options"] = ["un", "deux"]

    assert problems_with(tmp_path, questions) == [
        "demo.json: demo-001: en and fr have a different number of options"
    ]


def test_an_untranslated_explanation_is_found(tmp_path: Path) -> None:
    questions = good_questions()
    questions[1]["fr"]["explanation"] = questions[1]["en"]["explanation"]

    assert problems_with(tmp_path, questions) == [
        "demo.json: demo-002: the French explanation isn't translated"
    ]


def test_an_unknown_skill_is_found(tmp_path: Path) -> None:
    folder = write(
        tmp_path, [{**q, "id": q["id"].replace("demo", "nope")} for q in good_questions()], "nope"
    )

    assert check_bank(folder, SKILLS) == ["nope.json: skill 'nope' isn't in skills.csv"]


# --- loading -----------------------------------------------------------------


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_loading_creates_the_quiz_and_is_safe_to_repeat(
    db_session: Session, tmp_path: Path
) -> None:
    f.make_skill(db_session, id="demo")
    banks = read_bank(write(tmp_path, good_questions()))

    first = load_bank(db_session, banks)
    second = load_bank(db_session, banks)

    assert first == second == (1, 9, 0)
    assert count(db_session, Assessment) == 1
    assert count(db_session, AssessmentQuestion) == 9
    row = db_session.get(AssessmentQuestion, question_uuid("demo-002"))
    assert row is not None
    assert (row.difficulty, row.correct_option, row.options_fr) == (
        "easy",
        2,
        ["un", "deux", "trois"],
    )


def test_an_edited_question_is_updated_in_place(db_session: Session, tmp_path: Path) -> None:
    f.make_skill(db_session, id="demo")
    questions = good_questions()
    load_bank(db_session, read_bank(write(tmp_path, questions)))
    questions[0]["en"]["prompt"] = "A clearer English question?"

    load_bank(db_session, read_bank(write(tmp_path, questions)))

    row = db_session.get(AssessmentQuestion, question_uuid("demo-001"))
    assert row is not None and row.prompt_en == "A clearer English question?"


def test_a_removed_question_is_deleted_unless_an_attempt_drew_it(
    db_session: Session, tmp_path: Path
) -> None:
    skill = f.make_skill(db_session, id="demo")
    questions = good_questions()
    load_bank(db_session, read_bank(write(tmp_path, questions)))

    assert load_bank(db_session, read_bank(write(tmp_path, questions[:8])))[2] == 1
    assert db_session.get(AssessmentQuestion, question_uuid("demo-009")) is None

    quiz = db_session.scalars(select(Assessment).where(Assessment.skill_id == skill.id)).one()
    drawn = db_session.get(AssessmentQuestion, question_uuid("demo-008"))
    assert drawn is not None
    f.make_answer(db_session, f.make_attempt(db_session, f.make_user(db_session), quiz), drawn)
    with pytest.raises(QuestionInUseError):
        load_bank(db_session, read_bank(write(tmp_path, questions[:7])))


def test_an_all_of_the_above_option_is_found(tmp_path: Path) -> None:
    """M11.9: one right option only, for bank files and agent drafts alike."""
    questions = good_questions()
    questions[0]["en"]["options"] = ["one", "two", "All of the above"]
    questions[0]["fr"]["options"] = ["un", "deux", "Toutes les réponses ci-dessus"]

    problems = problems_with(tmp_path, questions)

    assert len(problems) == 2  # the English and the French option
    assert all("all of the above" in p for p in problems)
