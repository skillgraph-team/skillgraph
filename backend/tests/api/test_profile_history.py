"""Profile history (M12.7, D-046): each rebuild records what changed and why. Needs the
test database. Made-up profile entries only.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import ProfileChange, User, UserSkill
from app.services.skill_profile import build_profile
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import sign_up

EMAIL = "history-student@example.com"
PROJECT = {"title": "Library app", "description": "A library management app with Django."}


@pytest.fixture
def student(client: TestClient, db_session: Session) -> Iterator[TestClient]:
    load_taxonomy(db_session)
    sign_up(client, EMAIL)
    yield client


def history(client: TestClient, **params: Any) -> Any:
    response = client.get("/profile/history", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def rows(client: TestClient, skill: str) -> list[tuple[str, str]]:
    items = history(client, page_size=50)["items"]
    return [(h["change"], h["cause"]) for h in items if h["skill_id"] == skill]


def test_adding_a_source_records_added_skills_with_their_evidence(student: TestClient) -> None:
    assert student.post("/profile/projects", json=PROJECT).status_code == 201

    items = history(student)["items"]
    django = next(h for h in items if h["skill_id"] == "django")
    assert (django["change"], django["cause"]) == ("added", "new_source")
    assert django["names"]["en"] == "Django"  # names for the screens (M12.8)
    assert (django["status_before"], django["status_after"]) == (None, "unverified")
    assert [e["type"] for e in django["evidence"]] == ["manual_project"]
    assert django["evidence"][0]["reason_code"]
    assert len({h["build_id"] for h in items}) == 1  # one rebuild


def test_a_rebuild_without_changes_records_nothing(student: TestClient) -> None:
    student.post("/profile/projects", json=PROJECT)
    total = history(student)["total"]
    assert student.post("/skills/build").status_code == 200
    assert history(student)["total"] == total


def test_a_status_move_is_recorded_once_with_its_direction(
    student: TestClient, db_session: Session
) -> None:
    student.post("/profile/projects", json=PROJECT)
    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    db_session.execute(
        update(UserSkill)
        .where(UserSkill.user_id == user.id, UserSkill.skill_id == "django")
        .values(status="claimed")
    )
    db_session.commit()

    student.post("/skills/build")
    student.post("/skills/build")  # nothing moves the second time

    assert rows(student, "django") == [("changed", "rebuild"), ("added", "new_source")]
    moved = history(student)["items"][0]
    assert (moved["status_before"], moved["status_after"]) == ("claimed", "unverified")
    assert (moved["status_move"], moved["confidence_move"]) == ("down", None)


def test_removing_a_source_records_a_correction(student: TestClient) -> None:
    project = student.post("/profile/projects", json=PROJECT).json()
    assert student.delete(f"/profile/projects/{project['id']}").status_code == 204

    assert rows(student, "django") == [("removed", "correction"), ("added", "new_source")]
    removed = history(student)["items"][0]
    assert (removed["status_after"], removed["evidence"]) == (None, [])


def test_the_cause_is_passed_through(student: TestClient, db_session: Session) -> None:
    student.post("/profile/projects", json=PROJECT)
    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    db_session.execute(
        update(UserSkill)
        .where(UserSkill.user_id == user.id, UserSkill.skill_id == "django")
        .values(status="claimed")
    )
    build_profile(db_session, user, cause="assessment")
    causes = db_session.scalars(
        select(ProfileChange.cause).where(ProfileChange.change == "changed")
    ).all()
    assert causes and set(causes) == {"assessment"}


def test_pages_newest_first(student: TestClient) -> None:
    project = student.post("/profile/projects", json=PROJECT).json()
    student.delete(f"/profile/projects/{project['id']}")
    full = history(student, page_size=50)
    first = history(student, page=1, page_size=1)
    second = history(student, page=2, page_size=1)
    assert first["total"] == full["total"] >= 2
    assert [first["items"][0]["id"], second["items"][0]["id"]] == [
        h["id"] for h in full["items"][:2]
    ]
    assert first["items"][0]["change"] == "removed"
    assert student.get("/profile/history", params={"page_size": 51}).status_code == 422


def test_needs_a_login(client: TestClient) -> None:
    assert client.get("/profile/history").status_code == 401
