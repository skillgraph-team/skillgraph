"""Assessments (M11.4, D-020): what a student can take to prove a skill, and their attempts.

- `assessments`: one quiz (or, from M11.6, practical task) for one skill. Shared data.
- `assessment_questions`: one multiple-choice question of a quiz, in English **and**
  French (both required). `correct_option` is the answer key: it never leaves the server.
  `status`: only `approved` ones are drawn; Assessment Agent drafts (`origin: agent`)
  start `pending` until a person approves them (M11.9).
- `assessment_attempts`: one try by one user. Personal: deleted with the user. The
  server sets `started_at` and `deadline_at`; the browser's timer is only a display.
- `assessment_answers`: one drawn question of an attempt, in screen order, with the
  option the student chose (empty until they submit). Deleted with its attempt.

Rules: docs/design/assessments.md. Who reads and writes these: app/services/assessments.py.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, user_ref, uuid_pk
from app.db.values import (
    AssessmentFormat,
    ContentLanguage,
    QuestionDifficulty,
    QuestionOrigin,
    QuestionStatus,
)


class Assessment(Base):
    """One assessment of one skill. At most one of each format per skill."""

    __tablename__ = "assessments"
    __table_args__ = (one_of("format", AssessmentFormat), UniqueConstraint("skill_id", "format"))

    id: Mapped[uuid_pk]
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="RESTRICT"), index=True)
    format: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[created_at]


class AssessmentQuestion(Base):
    """A multiple-choice question. `options_en` / `options_fr` are lists of option texts in
    the same order; `correct_option` is the 0-based index of the right one."""

    __tablename__ = "assessment_questions"
    __table_args__ = (
        one_of("difficulty", QuestionDifficulty),
        one_of("status", QuestionStatus),
        one_of("origin", QuestionOrigin),
        CheckConstraint(
            "jsonb_typeof(options_en) = 'array' AND jsonb_typeof(options_fr) = 'array'"
            " AND jsonb_array_length(options_en) >= 2"
            " AND jsonb_array_length(options_en) = jsonb_array_length(options_fr)",
            name="options_match",
        ),
        CheckConstraint(
            "correct_option >= 0 AND correct_option < jsonb_array_length(options_en)",
            name="correct_option_range",
        ),
    )

    id: Mapped[uuid_pk]
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    difficulty: Mapped[str] = mapped_column(String(10))
    prompt_en: Mapped[str] = mapped_column(Text)
    prompt_fr: Mapped[str] = mapped_column(Text)
    options_en: Mapped[list[str]] = mapped_column(JSONB)
    options_fr: Mapped[list[str]] = mapped_column(JSONB)
    correct_option: Mapped[int]
    explanation_en: Mapped[str] = mapped_column(Text)
    explanation_fr: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), server_default="approved")
    """Only `approved` questions are drawn (M11.9)."""
    origin: Mapped[str] = mapped_column(String(10), server_default="bank")
    reviewed_by: Mapped[str | None]
    """Who approved, edited or rejected an agent draft (free text, e.g. a name)."""
    created_at: Mapped[created_at]


class AssessmentAttempt(Base):
    """One try at an assessment. Open while `finished_at` is empty; then `passed` and
    `score` are set. `incomplete` = not submitted within the time (graded as not passed)."""

    __tablename__ = "assessment_attempts"
    __table_args__ = (
        one_of("content_language", ContentLanguage),
        CheckConstraint("(finished_at IS NULL) = (passed IS NULL)", name="finished_has_result"),
        CheckConstraint("NOT (incomplete AND passed)", name="incomplete_not_passed"),
        CheckConstraint("deadline_at > started_at", name="deadline_after_start"),
        # At most one open attempt per user and assessment (T-326).
        Index(
            "uq_assessment_attempts_one_open",
            "user_id",
            "assessment_id",
            unique=True,
            postgresql_where=text("finished_at IS NULL"),
        ),
    )

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="RESTRICT"), index=True
    )
    content_language: Mapped[str] = mapped_column(String(2))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[int | None]
    max_score: Mapped[int]
    passed: Mapped[bool | None]
    incomplete: Mapped[bool] = mapped_column(server_default="false")
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    """Practical tasks (M11.6): the submitted `repo` and the `last_check` of it."""


class AssessmentAnswer(Base):
    """One drawn question of an attempt (`position` from 1), and the student's choice."""

    __tablename__ = "assessment_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "position"),
        UniqueConstraint("attempt_id", "question_id"),
    )

    id: Mapped[uuid_pk]
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="RESTRICT"), index=True
    )
    position: Mapped[int]
    chosen_option: Mapped[int | None]
    correct: Mapped[bool | None]
