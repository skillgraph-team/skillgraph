"""Self-test results as evidence (M11.8, D-040): a quiz a user took alone is practice, so
each finished attempt becomes one `self_test` evidence record, a claim type.

- One `sources` row of kind `self_test` per user and assessment (`details` holds the
  `assessment_id`), so repeating the same quiz counts once for confidence.
- `self_test_findings(session, source)` reads that user's finished attempts at that
  assessment and returns one finding each: quote `Quiz 5/6` (never translated), the
  attempt's facts in `location`, the content language. Like the other finders, it reads
  stored data only, so a profile rebuild recreates the same evidence.
- `record_self_test(session, user_id, assessment)` is called when an attempt finishes
  (submitted, late, or timed out): it makes sure the source exists, then brings it into
  the profile (`add_rules_only_source`): a rules-built profile is rebuilt by the rules; an
  agent-built one keeps the agents' judgements and only the tested skill is recomputed.

The link is judged from the result alone by `judge` (app/skills/judge.py), never by an
agent: passed → supports; not passed or incomplete → weak, which never lowers anything.
Like the other services this flushes but never commits.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assessment, AssessmentAttempt, Source, User
from app.services import usage
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.skills.findings import Finding

FORMAT_LABELS = {"quiz": "Quiz", "practical_task": "Practical task"}


def self_test_findings(session: Session, source: Source) -> list[Finding]:
    assessment = session.get(Assessment, uuid.UUID(str(source.details["assessment_id"])))
    if assessment is None:
        return []
    attempts = session.scalars(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.user_id == source.user_id,
            AssessmentAttempt.assessment_id == assessment.id,
            AssessmentAttempt.finished_at.is_not(None),
        )
        .order_by(AssessmentAttempt.finished_at)
    )
    label = FORMAT_LABELS.get(assessment.format, assessment.format)
    return [
        Finding(
            type="self_test",
            quote=f"{label} {attempt.score or 0}/{attempt.max_score}",
            location={
                "assessment_id": str(assessment.id),
                "attempt_id": str(attempt.id),
                "format": assessment.format,
                "score": attempt.score or 0,
                "max_score": attempt.max_score,
                "passed": bool(attempt.passed),
                "incomplete": attempt.incomplete,
                "finished_at": attempt.finished_at.isoformat() if attempt.finished_at else None,
                "content_language": attempt.content_language,
            },
            language=attempt.content_language,
            skill_ids=[assessment.skill_id],
        )
        for attempt in attempts
    ]


def save_self_test_evidence(session: Session, source: Source) -> list[FoundEvidence]:
    return replace_source_evidence(session, source, self_test_findings(session, source))


def record_self_test(session: Session, user_id: uuid.UUID, assessment: Assessment) -> None:
    """An attempt at `assessment` just finished: keep its evidence and update the profile."""
    from app.services.skill_profile import add_rules_only_source  # here: it imports us

    source = _source(session, user_id, assessment)
    usage.count(session, "assessment_finished")
    user = session.get(User, user_id)
    assert user is not None
    add_rules_only_source(session, user, source, cause="assessment")


def _source(session: Session, user_id: uuid.UUID, assessment: Assessment) -> Source:
    for source in session.scalars(
        select(Source).where(Source.user_id == user_id, Source.kind == "self_test")
    ):
        if source.details.get("assessment_id") == str(assessment.id):
            return source
    source = Source(
        user_id=user_id,
        kind="self_test",
        title=f"{FORMAT_LABELS.get(assessment.format, assessment.format)}: {assessment.skill_id}",
        details={
            "assessment_id": str(assessment.id),
            "skill_id": assessment.skill_id,
            "format": assessment.format,
        },
    )
    session.add(source)
    session.flush()
    return source
