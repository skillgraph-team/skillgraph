"""Plans and usage limits (M16.1, D-027): each limit is enforced and resets as specified.
Needs the test database; every row is made up.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.db.models import AuditEntry
from app.services import plans
from app.services.plans import PlanLimitReachedError, week_start
from tests.db import factories as f

# A Wednesday; its week started Monday 2026-12-07 and resets Monday 2026-12-14.
NOW = datetime(2026, 12, 9, 15, 30, tzinfo=UTC)
MONDAY = datetime(2026, 12, 7, tzinfo=UTC)
NEXT_MONDAY = MONDAY + timedelta(days=7)


def test_the_week_starts_on_monday_utc() -> None:
    assert week_start(NOW) == MONDAY
    assert week_start(MONDAY) == MONDAY
    assert week_start(MONDAY - timedelta(seconds=1)) == MONDAY - timedelta(days=7)


def test_agent_runs_per_week(db_session: Session) -> None:
    user = f.make_user(db_session)
    for _ in range(3):
        f.make_run(db_session, user, status="succeeded", started_at=NOW)
    f.make_run(db_session, user, status="failed", started_at=NOW)  # failed: not counted
    f.make_run(db_session, user, workflow="eval", started_at=NOW)  # not an agent run of theirs

    with pytest.raises(PlanLimitReachedError) as caught:
        plans.check_user(db_session, user, "agent_runs_per_week", now=NOW)
    error = caught.value
    assert (error.limit, error.max, error.used, error.resets_at) == (
        "agent_runs_per_week",
        3,
        3,
        NEXT_MONDAY,
    )
    # Next week the count starts again.
    plans.check_user(db_session, user, "agent_runs_per_week", now=NEXT_MONDAY)
    # Premium has more.
    user.plan = "premium"
    plans.check_user(db_session, user, "agent_runs_per_week", now=NOW)


def test_runs_from_last_week_do_not_count(db_session: Session) -> None:
    user = f.make_user(db_session)
    for _ in range(3):
        f.make_run(db_session, user, status="succeeded", started_at=MONDAY - timedelta(hours=1))
    plans.check_user(db_session, user, "agent_runs_per_week", now=NOW)


def test_documents_never_reset_but_deleting_one_frees_a_place(db_session: Session) -> None:
    user = f.make_user(db_session)
    sources = [f.make_source(db_session, user, kind=k) for k in ("cv", "linkedin_pdf")]
    sources += [f.make_source(db_session, user, kind="certificate") for _ in range(3)]
    f.make_source(db_session, user, kind="github_repo")  # not an uploaded document

    with pytest.raises(PlanLimitReachedError) as caught:
        plans.check_user(db_session, user, "documents", now=NOW)
    assert (caught.value.max, caught.value.resets_at) == (5, None)

    db_session.delete(sources[0])
    db_session.flush()
    plans.check_user(db_session, user, "documents", now=NOW)


def test_active_postings(db_session: Session) -> None:
    org = f.make_organization(db_session)
    for status in ("pending", "approved", "withdrawn", "rejected"):
        f.make_opportunity(db_session, organization_id=org.id, status=status)

    with pytest.raises(PlanLimitReachedError) as caught:
        plans.check_organization(db_session, org, "active_postings", now=NOW)
    assert (caught.value.used, caught.value.max) == (2, 2)
    org.plan = "premium"
    plans.check_organization(db_session, org, "active_postings", now=NOW)


def test_contact_requests_per_week(db_session: Session) -> None:
    org = f.make_organization(db_session)
    for days_ago in [0] * 10 + [5]:  # ten this week, one in the week before
        db_session.add(
            AuditEntry(
                action="contact_requested",
                organization_id=org.id,
                created_at=NOW - timedelta(days=days_ago),
            )
        )
    db_session.flush()

    with pytest.raises(PlanLimitReachedError) as caught:
        plans.check_organization(db_session, org, "contact_requests_per_week", now=NOW)
    assert (caught.value.used, caught.value.resets_at) == (10, NEXT_MONDAY)
    plans.check_organization(db_session, org, "contact_requests_per_week", now=NEXT_MONDAY)


def test_universities_have_no_limits(db_session: Session) -> None:
    org = f.make_organization(db_session, kind="university")
    for _ in range(3):
        f.make_opportunity(db_session, organization_id=org.id, status="approved")
    plans.check_organization(db_session, org, "active_postings", now=NOW)
    assert plans.organization_usage(db_session, org, now=NOW).limits == []


def test_usage_lists_every_limit(db_session: Session) -> None:
    user = f.make_user(db_session)
    f.make_source(db_session, user, kind="cv")
    usage = plans.user_usage(db_session, user, now=NOW)
    assert usage.plan == "free"
    assert [(u.limit, u.used, u.max, u.resets_at) for u in usage.limits] == [
        ("agent_runs_per_week", 0, 3, NEXT_MONDAY),
        ("documents", 1, 5, None),
    ]
