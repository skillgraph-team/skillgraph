"""Assessment Agent drafts and their review (M11.9). Needs the test database; the LLM is a
scripted fake (recorded answers written in tests/agents/test_assessment_agent.py).

- Drafts are saved `pending` (origin `agent`), creating the skill's quiz if needed.
- **No pending question ever appears in an attempt**, nor counts toward starting one.
- Approving makes a draft drawable; rejecting never does; editing checks the content
  with the bank's rules and leaves the draft pending; a decided draft can't be decided again.
- Loading the bank files never deletes agent drafts.
"""

import json
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.assessment import DraftQuestion
from app.assessments.bank import load_bank, read_bank
from app.db.models import Assessment, AssessmentQuestion, Skill, User
from app.llm.client import LLMClient
from app.services import assessments, question_drafts
from tests.agents.test_assessment_agent import answer, question
from tests.db import factories as f
from tests.llm.fakes import ScriptedProvider


@pytest.fixture
def user(db_session: Session) -> User:
    f.make_skill(db_session, id="python", name_en="Python", name_fr="Python")
    return f.make_user(db_session)


def draft(session: Session, *numbers: int, difficulty: str = "medium") -> list[AssessmentQuestion]:
    llm = LLMClient(ScriptedProvider([answer([question(n, difficulty) for n in numbers])]))
    result = question_drafts.draft_questions(
        session,
        "python",
        difficulty,
        len(numbers),
        llm,  # type: ignore[arg-type]
    )
    return result.saved


def quiz_of(session: Session) -> Assessment:
    return session.scalars(select(Assessment).where(Assessment.skill_id == "python")).one()


def test_drafts_are_saved_pending_and_create_the_quiz(db_session: Session, user: User) -> None:
    saved = draft(db_session, 1, 2)

    assert [(q.status, q.origin) for q in saved] == [("pending", "agent")] * 2
    assert {q.assessment_id for q in saved} == {quiz_of(db_session).id}
    assert [q.id for q in question_drafts.list_drafts(db_session, "python")] == [
        q.id for q in saved
    ]


def test_a_pending_question_never_counts_toward_a_quiz(db_session: Session, user: User) -> None:
    draft(db_session, 1, 2, difficulty="easy")
    draft(db_session, 3, 4, difficulty="medium")
    draft(db_session, 5, 22, difficulty="hard")

    with pytest.raises(assessments.AssessmentUnavailableError):
        assessments.start_attempt(db_session, user, quiz_of(db_session).id, "en")
    assert assessments.recommendable_self_tests(db_session, user) == {}


def test_no_pending_question_ever_appears_in_an_attempt(db_session: Session, user: User) -> None:
    quiz = f.make_assessment(db_session, db_session.get(Skill, "python"))  # type: ignore[arg-type]
    for level in ("easy", "medium", "hard"):
        for _ in range(2):
            f.make_question(db_session, quiz, difficulty=level)
    pending = {
        q.id
        for level in ("easy", "medium", "hard")
        for q in draft(db_session, 1, 2, 3, difficulty=level)
    }

    for n in range(5):
        student = f.make_user(db_session)
        view, _ = assessments.start_attempt(db_session, student, quiz.id, "en")
        assert pending.isdisjoint({q.id for q in view.questions}), f"attempt {n}"


def test_an_approved_draft_can_be_drawn_and_a_rejected_one_cannot(
    db_session: Session, user: User
) -> None:
    easy = draft(db_session, 1, 2, difficulty="easy")
    medium = draft(db_session, 3, 4, difficulty="medium")
    hard = draft(db_session, 5, 22, difficulty="hard")
    for q in easy + medium + hard:
        question_drafts.approve(db_session, q.id, "Reviewer")
    extra = draft(db_session, 333, difficulty="easy")[0]
    question_drafts.reject(db_session, extra.id, "Reviewer")

    view, _ = assessments.start_attempt(db_session, user, quiz_of(db_session).id, "fr")

    assert {q.id for q in view.questions} == {q.id for q in easy + medium + hard}
    assert extra.status == "rejected" and extra.reviewed_by == "Reviewer"


def test_editing_checks_the_content_and_keeps_the_draft_pending(
    db_session: Session, user: User
) -> None:
    [saved] = draft(db_session, 1)
    fixed = DraftQuestion.model_validate(question(1) | {"answer": 2})

    question_drafts.edit(db_session, saved.id, fixed, "Reviewer")

    assert (saved.correct_option, saved.status) == (2, "pending")
    broken = question_drafts.as_draft(saved).model_copy(deep=True)
    broken.fr.explanation = broken.en.explanation
    with pytest.raises(question_drafts.InvalidDraftError):
        question_drafts.edit(db_session, saved.id, broken, "Reviewer")


def test_a_decided_draft_cant_be_decided_again(db_session: Session, user: User) -> None:
    [saved] = draft(db_session, 1)
    question_drafts.approve(db_session, saved.id, "Reviewer")

    with pytest.raises(question_drafts.NotPendingError):
        question_drafts.reject(db_session, saved.id, "Someone else")
    with pytest.raises(question_drafts.DraftNotFoundError):
        question_drafts.approve(db_session, uuid.uuid4(), "Reviewer")


def test_loading_the_bank_never_deletes_agent_drafts(
    db_session: Session, user: User, tmp_path
) -> None:
    levels = ["easy"] * 3 + ["medium"] * 3 + ["hard"] * 3
    bank = {
        "skill_id": "python",
        "questions": [
            {
                "id": f"python-{i:03d}",
                "difficulty": level,
                "answer": 0,
                "en": {
                    "prompt": f"Bank question {i}?",
                    "options": ["a", "b"],
                    "explanation": f"E {i}.",
                },
                "fr": {
                    "prompt": f"Question {i} ?",
                    "options": ["a", "b"],
                    "explanation": f"F {i}.",
                },
            }
            for i, level in enumerate(levels, start=1)
        ],
    }
    (tmp_path / "python.json").write_text(json.dumps(bank), encoding="utf-8")
    load_bank(db_session, read_bank(tmp_path))
    [saved] = draft(db_session, 1)

    load_bank(db_session, read_bank(tmp_path))

    assert db_session.get(AssessmentQuestion, saved.id) is not None
