"""Tests for M18.4: the consent text changed, so a consent given to the old text no longer
allows reading GitHub. Nothing the user has is lost meanwhile, and they can still withdraw."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Profile, Source, User
from app.services.github_consent import GITHUB_CONSENT_TEXT_DATE
from app.services.resync import eligible_users
from tests.api.test_added_repos import add, cache, fake, student  # noqa: F401
from tests.api.test_auth import error_code
from tests.api.test_github import import_github
from tests.api.test_run_privacy import finished_run, rows_with_the_mark
from tests.fixtures.github.fake_github import FakeGitHub

CONSENT = "/profile/github-consent"
OLD = GITHUB_CONSENT_TEXT_DATE - timedelta(seconds=1)


def set_consent(session: Session, at: datetime) -> None:
    session.scalars(select(Profile)).one().github_consent_at = at
    session.commit()


def repos(session: Session) -> int:
    session.expire_all()
    return len(session.scalars(select(Source).where(Source.kind == "github_repo")).all())


@pytest.fixture
def renewing(student: TestClient, db_session: Session) -> TestClient:  # noqa: F811
    """Has imported repos, and agreed to the old text only."""
    set_consent(db_session, OLD)
    return student


def test_agreeing_from_the_first_moment_of_the_texts_day_counts(
    student: TestClient, db_session: Session  # noqa: F811
) -> None:  # fmt: skip
    set_consent(db_session, GITHUB_CONSENT_TEXT_DATE)

    assert student.get(CONSENT).json()["consented_at"] is not None
    assert import_github(student).status_code == 200


def test_an_old_consent_allows_nothing_and_loses_nothing(
    renewing: TestClient, db_session: Session, fake: FakeGitHub  # noqa: F811
) -> None:  # fmt: skip
    had, asked = repos(db_session), len(fake.requests)

    # No consent, but a username: how the frontend knows it's a renewal.
    assert renewing.get(CONSENT).json() == {
        "consented_at": None, "github_username": "test-student"
    }  # fmt: skip
    for response in (import_github(renewing), add(renewing)):
        assert (response.status_code, error_code(response)) == (403, "github_consent_required")

    assert len(fake.requests) == asked
    assert repos(db_session) == had > 0


def test_agreeing_again_replaces_the_old_consent(renewing: TestClient) -> None:
    given = datetime.fromisoformat(renewing.put(CONSENT).json()["consented_at"])

    assert given > GITHUB_CONSENT_TEXT_DATE
    assert import_github(renewing).status_code == 200
    assert add(renewing).status_code == 200


def test_the_weekly_resync_leaves_them_out(renewing: TestClient, db_session: Session) -> None:
    assert eligible_users(db_session) == []

    renewing.put(CONSENT)

    assert len(eligible_users(db_session)) == 1


@pytest.mark.parametrize("renewed", [False, True])
def test_withdrawing_deletes_everything_since_the_first_consent(
    renewing: TestClient, db_session: Session, cache: Path, renewed: bool  # noqa: F811
) -> None:  # fmt: skip
    user = db_session.scalars(select(User)).one()
    user.created_at = OLD - timedelta(days=30)
    set_consent(db_session, OLD - timedelta(days=20))
    under_the_old_consent = datetime.now(UTC) - timedelta(days=10)
    finished_run(
        db_session, user, "build_profile", {"added": [str(uuid.uuid4())]},
        finished_at=under_the_old_consent,
    )  # fmt: skip
    db_session.commit()
    if renewed:
        renewing.put(CONSENT)

    assert renewing.delete(CONSENT).status_code == 204

    assert repos(db_session) == 0
    assert list(cache.iterdir()) == []
    assert rows_with_the_mark(db_session) == {}
    assert renewing.get(CONSENT).json() == {"consented_at": None, "github_username": None}
