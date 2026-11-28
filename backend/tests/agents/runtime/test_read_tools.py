"""Tests for the read-only tools (M5.2): get profile, get evidence, get opportunity.
They see only the one user they were built for, and can't write. Needs the test
database. All data is made up."""

import uuid
from collections.abc import Iterator
from datetime import date

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import InternalError
from sqlalchemy.orm import Session

from app.agents.runtime.read_only import ReadOnlySession, ReadOnlyViolationError, read_only_session
from app.agents.runtime.read_tools import (
    EvidenceQuery,
    OpportunityQuery,
    ProfileQuery,
    build_read_tools,
)
from app.db.models import Profile, Skill, User
from app.services.skill_profile import build_profile
from app.skills.taxonomy import load_taxonomy
from tests.db.factories import (
    make_experience,
    make_opportunity,
    make_profile,
    make_requirement,
    make_source,
    make_user,
)

CV = "Skills: Python, Docker\nProjects\nBuilt a REST API with FastAPI and PostgreSQL."


@pytest.fixture
def student(db_session: Session) -> User:
    load_taxonomy(db_session)
    user = make_user(db_session)
    profile = make_profile(db_session, user, headline="Student")
    make_experience(db_session, profile, organization="Example Co", role="Intern")
    make_source(db_session, user, text=CV, language="en")
    build_profile(db_session, user, today=date(2026, 11, 28))
    db_session.flush()
    return user


@pytest.fixture
def read_session(db_session: Session) -> Iterator[ReadOnlySession]:
    session = ReadOnlySession(bind=db_session.connection())
    yield session
    session.close()


def tools(session: ReadOnlySession, user: User):  # type: ignore[no-untyped-def]
    return {t.name: t for t in build_read_tools(session, user.id)}


def test_there_are_exactly_three_read_tools(read_session: ReadOnlySession, student: User) -> None:
    assert sorted(tools(read_session, student)) == [
        "get_evidence",
        "get_opportunity",
        "get_profile",
    ]


def test_get_profile_returns_entries_and_skills(
    read_session: ReadOnlySession, student: User
) -> None:
    profile = tools(read_session, student)["get_profile"].run(ProfileQuery())

    assert profile.headline == "Student"
    assert [(e.organization, e.role) for e in profile.experience] == [("Example Co", "Intern")]
    assert {"python", "docker"} <= {s.skill_id for s in profile.skills}


def test_get_evidence_quotes_stay_as_written(read_session: ReadOnlySession, student: User) -> None:
    found = tools(read_session, student)["get_evidence"].run(EvidenceQuery(skill_id="python"))

    assert found.items
    assert {i.skill_id for i in found.items} == {"python"}
    assert all(i.quote in CV for i in found.items)
    assert all(i.judgement in ("supports", "weak") for i in found.items)


def test_get_evidence_without_a_skill_returns_all(
    read_session: ReadOnlySession, student: User
) -> None:
    found = tools(read_session, student)["get_evidence"].run(EvidenceQuery())

    assert {"python", "docker"} <= {i.skill_id for i in found.items}


def test_tools_only_see_their_own_user(
    db_session: Session, read_session: ReadOnlySession, student: User
) -> None:
    other = make_user(db_session)
    make_profile(db_session, other, headline="Someone else")
    db_session.flush()

    mine = tools(read_session, student)["get_profile"].run(ProfileQuery())
    theirs = tools(read_session, other)

    assert mine.headline == "Student"
    assert theirs["get_profile"].run(ProfileQuery()).skills == []
    assert theirs["get_evidence"].run(EvidenceQuery()).items == []


def test_get_opportunity_returns_posting_and_requirements(
    db_session: Session, read_session: ReadOnlySession, student: User
) -> None:
    posting = make_opportunity(db_session, description="Python and PostgreSQL.")
    make_requirement(db_session, posting, raw_text="Python", skill_id="python")
    make_requirement(db_session, posting, raw_text="Team spirit", importance="nice_to_have")
    db_session.flush()

    found = tools(read_session, student)["get_opportunity"].run(
        OpportunityQuery(opportunity_id=str(posting.id))
    )

    assert found.title == "Backend intern"
    assert found.description == "Python and PostgreSQL."
    assert sorted((r.raw_text, r.skill_id, r.importance) for r in found.requirements) == [
        ("Python", "python", "required"),
        ("Team spirit", None, "nice_to_have"),
    ]


def test_unknown_opportunity_is_an_error(read_session: ReadOnlySession, student: User) -> None:
    with pytest.raises(LookupError):
        tools(read_session, student)["get_opportunity"].run(
            OpportunityQuery(opportunity_id=str(uuid.uuid4()))
        )


# --- no writes -----------------------------------------------------------------------


def test_read_only_session_refuses_new_rows(read_session: ReadOnlySession) -> None:
    read_session.add(Skill(id="made_up_skill", name_en="x", name_fr="x", name_ar="x"))

    with pytest.raises(ReadOnlyViolationError):
        read_session.flush()


def test_read_only_session_refuses_changes(read_session: ReadOnlySession, student: User) -> None:
    profile = read_session.query(Profile).filter_by(user_id=student.id).one()
    profile.headline = "Hacked"

    with pytest.raises(ReadOnlyViolationError):
        read_session.flush()


def test_read_only_session_refuses_update_statements(read_session: ReadOnlySession) -> None:
    from sqlalchemy import update

    with pytest.raises(ReadOnlyViolationError):
        read_session.execute(update(Profile).values(headline="Hacked"))


def test_production_read_only_session_is_read_only_in_the_database(test_engine: Engine) -> None:
    """Even raw SQL can't write: the database transaction itself is READ ONLY."""
    with read_only_session(test_engine) as session, pytest.raises(InternalError):
        session.execute(text("UPDATE profiles SET headline = 'Hacked'"))
