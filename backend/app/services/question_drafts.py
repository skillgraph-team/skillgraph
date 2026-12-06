"""Assessment Agent drafts and their review (M11.9): drafted questions are saved as
`pending` and are never drawn until a person approves them.

- `draft_questions(session, skill_id, difficulty, count, llm)` runs the Assessment Agent
  (app/agents/assessment.py) with the skill's existing prompts, and saves each checked
  draft as a question with `origin: agent`, `status: pending`. It creates the skill's quiz
  if there isn't one yet.
- `list_drafts`, `approve`, `reject`, `edit`: the review. `edit` replaces a pending
  draft's content (checked with the same rules as bank files) and leaves it pending, so
  the reviewer approves what they finally read. Approved and rejected drafts can't be
  edited or reviewed again here. `reviewed_by` records who decided.

Only `approved` questions are ever drawn (app/services/assessments.py). The command for
reviewers is `python -m app.assessments.review`. Like the other services this flushes
but never commits.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.assessment import DraftQuestion, assessment_context, assessment_runner
from app.agents.runtime.messages import AgentMessage
from app.assessments.bank import content_problems
from app.db.models import Assessment, AssessmentQuestion, Skill
from app.db.values import QuestionDifficulty
from app.llm.client import LLMClient


class DraftError(Exception):
    """Base of the errors below. Raised by the command, never sent by the API."""


class UnknownSkillError(DraftError):
    pass


class DraftNotFoundError(DraftError):
    pass


class NotPendingError(DraftError):
    """Only a pending draft can be approved, rejected or edited."""


class InvalidDraftError(DraftError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class DraftResult:
    saved: list[AssessmentQuestion]
    corrections: list[dict[str, str]]
    """Drafts the guardrail dropped: `why` and the English `prompt`."""


def draft_questions(
    session: Session,
    skill_id: str,
    difficulty: QuestionDifficulty,
    count: int,
    llm: LLMClient,
) -> DraftResult:
    skill = session.get(Skill, skill_id)
    if skill is None:
        raise UnknownSkillError(skill_id)
    quiz = _quiz(session, skill_id)
    existing = list(
        session.scalars(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == quiz.id)
            .order_by(AssessmentQuestion.created_at)
        )
    )
    context = assessment_context(
        skill_id=skill_id,
        name_en=skill.name_en,
        name_fr=skill.name_fr or skill.name_en,
        difficulty=difficulty,
        count=count,
        existing=[q.prompt_en for q in existing],
    )
    message = AgentMessage(
        sender="orchestrator",
        recipient="assessment",
        task="draft_questions",
        expected_schema="assessment_drafts_v1",
        context=context,
        language="en",
    ).start()
    result = assessment_runner(llm, existing_fr=[q.prompt_fr for q in existing])(message)
    saved = []
    for raw in result["drafts"]:  # type: ignore[union-attr]
        draft = DraftQuestion.model_validate(raw)
        question = AssessmentQuestion(assessment_id=quiz.id, origin="agent", status="pending")
        _fill(question, draft)
        session.add(question)
        saved.append(question)
    session.flush()
    corrections = [dict(c) for c in result["corrections"]]  # type: ignore[union-attr,arg-type]
    return DraftResult(saved=saved, corrections=corrections)


def list_drafts(session: Session, skill_id: str | None = None) -> list[AssessmentQuestion]:
    """Pending drafts, oldest first."""
    query = (
        select(AssessmentQuestion)
        .join(Assessment, Assessment.id == AssessmentQuestion.assessment_id)
        .where(AssessmentQuestion.status == "pending")
        .order_by(AssessmentQuestion.created_at)
    )
    if skill_id:
        query = query.where(Assessment.skill_id == skill_id)
    return list(session.scalars(query))


def approve(session: Session, question_id: uuid.UUID, reviewer: str) -> AssessmentQuestion:
    return _decide(session, question_id, reviewer, "approved")


def reject(session: Session, question_id: uuid.UUID, reviewer: str) -> AssessmentQuestion:
    return _decide(session, question_id, reviewer, "rejected")


def edit(
    session: Session, question_id: uuid.UUID, draft: DraftQuestion, reviewer: str
) -> AssessmentQuestion:
    """Replace a pending draft's content; it stays pending until approved."""
    question = pending_draft(session, question_id)
    problems = content_problems(draft.en, draft.fr, draft.answer)
    if problems:
        raise InvalidDraftError(problems)
    _fill(question, draft)
    question.reviewed_by = reviewer
    session.flush()
    return question


def as_draft(question: AssessmentQuestion) -> DraftQuestion:
    """A question in the bank's format, for showing and editing."""
    return DraftQuestion.model_validate(
        {
            "difficulty": question.difficulty,
            "answer": question.correct_option,
            "en": {
                "prompt": question.prompt_en,
                "options": question.options_en,
                "explanation": question.explanation_en,
            },
            "fr": {
                "prompt": question.prompt_fr,
                "options": question.options_fr,
                "explanation": question.explanation_fr,
            },
        }
    )


def _decide(
    session: Session, question_id: uuid.UUID, reviewer: str, status: str
) -> AssessmentQuestion:
    question = pending_draft(session, question_id)
    question.status = status
    question.reviewed_by = reviewer
    session.flush()
    return question


def pending_draft(session: Session, question_id: uuid.UUID) -> AssessmentQuestion:
    question = session.get(AssessmentQuestion, question_id)
    if question is None or question.origin != "agent":
        raise DraftNotFoundError(question_id)
    if question.status != "pending":
        raise NotPendingError(question_id)
    return question


def _fill(question: AssessmentQuestion, draft: DraftQuestion) -> None:
    question.difficulty = draft.difficulty
    question.correct_option = draft.answer
    question.prompt_en, question.prompt_fr = draft.en.prompt, draft.fr.prompt
    question.options_en, question.options_fr = draft.en.options, draft.fr.options
    question.explanation_en, question.explanation_fr = draft.en.explanation, draft.fr.explanation


def _quiz(session: Session, skill_id: str) -> Assessment:
    quiz = session.scalar(
        select(Assessment).where(Assessment.skill_id == skill_id, Assessment.format == "quiz")
    )
    if quiz is None:
        quiz = Assessment(skill_id=skill_id, format="quiz")
        session.add(quiz)
        session.flush()
    return quiz
