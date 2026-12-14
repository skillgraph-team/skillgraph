"""get_or_create_profile when two requests create the same profile at once.

After sign-up the Sources page loads several endpoints in parallel; each found no profile
and inserted one, and the loser hit the unique index (a 500 on the demo's first visit).
"""

from typing import Any

import pytest
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.db.models import Profile
from app.services.profiles import get_or_create_profile
from tests.db.factories import make_profile, make_user


def test_creates_the_profile_once(db_session: Session) -> None:
    user = make_user(db_session)

    first = get_or_create_profile(db_session, user)
    second = get_or_create_profile(db_session, user)

    assert first.id == second.id


def test_another_request_created_it_first(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = make_user(db_session)
    # The other request's row, inserted after this request looked and found nothing.
    db_session.execute(insert(Profile).values(user_id=user.id))
    real_scalar = db_session.scalar
    calls = {"n": 0}

    def first_lookup_misses(statement: Any, *args: Any, **kwargs: Any) -> Any:
        calls["n"] += 1
        return None if calls["n"] == 1 else real_scalar(statement, *args, **kwargs)

    monkeypatch.setattr(db_session, "scalar", first_lookup_misses)

    profile = get_or_create_profile(db_session, user)

    monkeypatch.undo()
    rows = db_session.scalars(select(Profile).where(Profile.user_id == user.id)).all()
    assert [row.id for row in rows] == [profile.id]


def test_existing_profile_is_returned(db_session: Session) -> None:
    user = make_user(db_session)
    existing = make_profile(db_session, user)

    assert get_or_create_profile(db_session, user).id == existing.id
