"""Tests for GET /next-commit (M19.1): the suggestion from the user's saved repos, skills and
matches, what is left out, and the reason when there is none. Needs the test database; no
network. All data is made up."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, Skill, Source, User
from app.services.source_fingerprint import READ_MARK
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import sign_up
from tests.db import factories as f

EMAIL = "owner@example.com"


@pytest.fixture
def user(client: TestClient, db_session: Session) -> User:
    load_taxonomy(db_session)
    sign_up(client, EMAIL)
    user = db_session.scalars(select(User).where(User.email == EMAIL)).one()
    f.make_profile(db_session, user, github_username="me")
    return user


def add_repo(session: Session, user: User, name: str = "me/booking-api", **details: Any) -> Source:
    values: dict[str, Any] = {
        "owner": name.split("/")[0],
        "html_url": f"https://github.com/{name}",
        "description": None,
        "is_fork": False,
        "is_archived": False,
        "default_branch": "main",
        "pushed_at": datetime.now(UTC).isoformat(),
        "topics": [],
        "languages": {"Python": 60000},
        "language_shares": {"Python": 100.0},
        "commits": {"by_user": 9, "total": 9},
        READ_MARK: True,
    }
    return f.make_source(session, user, kind="github_repo", title=name, details=values | details)


def show(session: Session, user: User, source: Source, skill_id: str, **link: Any) -> Any:
    """The repo's code has `skill_id`, judged as `link` says (default: supports)."""
    skill = session.get(Skill, skill_id)
    assert skill is not None
    row = f.make_user_skill(session, user, skill, status="demonstrated")
    evidence = f.make_evidence(session, user, source, type="repo_code", quote="x")
    f.make_link(session, row, evidence, **({"reason_code": "code_use"} | link))
    return row


def add_match(
    session: Session, user: User, title: str, gaps: dict[str, str], **fields: Any
) -> Opportunity:
    posting_fields = fields.pop("posting", {})
    posting = f.make_opportunity(session, title=title, **posting_fields)
    rows = [
        {"skill_id": s, "importance": i, "kind": "missing", "raw_text": "", "priority": n}
        for n, (s, i) in enumerate(gaps.items(), start=1)
    ]
    values: dict[str, Any] = {"category": "partial", "score": 0.5, "gaps": rows}
    f.make_match(session, user, posting, **(values | fields))
    return posting


def get(client: TestClient) -> dict[str, Any]:
    response = client.get("/next-commit")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_it_needs_a_login(client: TestClient) -> None:
    assert client.get("/next-commit").status_code == 401


def test_the_suggestion_names_the_change_the_repo_and_the_internships(
    client: TestClient, db_session: Session, user: User
) -> None:
    repo = add_repo(db_session, user)
    add_match(db_session, user, "Nice", {"docker": "nice_to_have"}, score=0.6)
    needs = add_match(db_session, user, "Needs", {"docker": "required"})
    add_match(db_session, user, "Other", {"git": "required"})
    body = get(client)
    assert body["reason"] is None
    found = body["suggestion"]
    assert found["change"] == "docker"
    assert found["skill"]["skill_id"] == "docker"
    assert found["skill"]["names"]["en"] == "Docker"
    assert found["repo"] == {
        "source_id": str(repo.id),
        "name": "me/booking-api",
        "url": "https://github.com/me/booking-api",
    }
    assert (found["helps"], found["required"], found["matches"]) == (2, 1, 3)
    assert found["examples"][0] == {"id": str(needs.id), "title": "Needs"}
    assert [e["title"] for e in found["examples"]] == ["Needs", "Nice"]


def test_only_open_good_matches_count(client: TestClient, db_session: Session, user: User) -> None:
    add_repo(db_session, user)
    docker = {"docker": "required"}
    add_match(db_session, user, "Open", docker)
    add_match(db_session, user, "Weak", docker, category="weak")
    yesterday = date.today() - timedelta(days=2)
    add_match(db_session, user, "Closed", docker, posting={"closes_on": yesterday})
    found = get(client)["suggestion"]
    assert (found["helps"], found["matches"]) == (1, 1)


def test_at_most_three_internships_are_named(
    client: TestClient, db_session: Session, user: User
) -> None:
    add_repo(db_session, user)
    for n in range(5):
        add_match(db_session, user, f"P{n}", {"docker": "required"})
    found = get(client)["suggestion"]
    assert (found["helps"], len(found["examples"])) == (5, 3)


def test_a_skill_the_code_shows_is_not_suggested(
    client: TestClient, db_session: Session, user: User
) -> None:
    repo = add_repo(db_session, user)
    add_match(db_session, user, "A", {"docker": "required"})
    show(db_session, user, repo, "docker")
    assert get(client) == {"suggestion": None, "reason": "nothing"}


def test_a_teammates_dockerfile_means_that_repo_already_has_one(
    client: TestClient, db_session: Session, user: User
) -> None:
    repo = add_repo(db_session, user)
    add_match(db_session, user, "A", {"docker": "required"})
    show(db_session, user, repo, "docker", judgement="weak", reason_code="not_authored")
    assert get(client)["reason"] == "nothing"
    add_repo(db_session, user, "me/other")
    assert get(client)["suggestion"]["repo"]["name"] == "me/other"


@pytest.mark.parametrize("correction", ["hidden", "disputed"])
def test_a_skill_the_student_hid_or_disputed_is_not_suggested(
    client: TestClient, db_session: Session, user: User, correction: str
) -> None:
    add_repo(db_session, user)
    add_match(db_session, user, "A", {"docker": "required"})
    f.make_user_skill(db_session, user, db_session.get(Skill, "docker"), **{correction: True})
    assert get(client)["reason"] == "nothing"


def test_never_a_fork(client: TestClient, db_session: Session, user: User) -> None:
    add_repo(db_session, user, is_fork=True)
    add_match(db_session, user, "A", {"docker": "required"})
    assert get(client)["reason"] == "nothing"


def test_each_reason_for_having_no_suggestion(
    client: TestClient, db_session: Session, user: User
) -> None:
    assert get(client) == {"suggestion": None, "reason": "no_repos"}
    repo = add_repo(db_session, user)
    repo.details = {k: v for k, v in repo.details.items() if k != READ_MARK}
    db_session.flush()
    assert get(client)["reason"] == "repos_not_read"
    repo.details = {**repo.details, READ_MARK: True}
    db_session.flush()
    assert get(client)["reason"] == "no_matches"
    add_match(db_session, user, "A", {"docker": "required"}, category="weak")
    assert get(client)["reason"] == "no_good_matches"


def test_another_users_repos_and_matches_never_count(
    client: TestClient, db_session: Session, user: User
) -> None:
    other = f.make_user(db_session)
    add_repo(db_session, other, "other/app")
    add_match(db_session, other, "A", {"docker": "required"})
    assert get(client)["reason"] == "no_repos"
    add_repo(db_session, user)
    assert get(client)["reason"] == "no_matches"
