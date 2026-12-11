"""Tests for posting search (M13.6): `GET /opportunities/search`. Needs the test database;
the 33 curated postings are loaded and read by the rules (no network).

- No filter: every posting, newest first, paginated (`total`, `page`, `page_size`).
- Text: every word must appear, accents and case ignored ("developpeur" finds
  "Développeur"); skill names count in all three languages, so an Arabic term finds
  postings asking for that skill.
- Filters: skill (with the skills below it), location, work mode, kind, posting
  language, and the user's match category; combined filters all apply.
- Bad values are refused (422).
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement, Skill
from tests.api.test_matches import postings  # noqa: F401 (fixture)
from tests.api.test_profile import sign_up


@pytest.fixture
def student(client: TestClient, postings: None) -> TestClient:  # noqa: F811
    sign_up(client, "seeker@example.com")
    return client


def search(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get("/opportunities/search", params=params)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def titles(result: dict[str, Any]) -> set[str]:
    return {item["title"] for item in result["items"]}


def all_postings(session: Session) -> list[Opportunity]:
    return list(session.scalars(select(Opportunity)))


def test_no_filter_gives_every_posting_paginated(student: TestClient, db_session: Session) -> None:
    first = search(student, page_size=10)
    second = search(student, page_size=10, page=2)

    assert first["total"] == len(all_postings(db_session)) == 33
    assert (first["page"], first["page_size"], len(first["items"])) == (1, 10, 10)
    assert not titles(first) & titles(second)
    dates = [i["posted_on"] for i in first["items"] if i["posted_on"]]
    assert dates == sorted(dates, reverse=True)  # newest first


def test_text_ignores_accents_and_case(student: TestClient, db_session: Session) -> None:
    accented = next(o for o in all_postings(db_session) if "Développeur" in o.title)

    found = search(student, q="developpeur")

    assert accented.title in titles(found)
    assert search(student, q="DÉVELOPPEUR")["total"] == found["total"]


def test_every_word_must_match(student: TestClient) -> None:
    python = search(student, q="python")["total"]
    narrower = search(student, q="python backend")["total"]
    assert 0 < narrower <= python


def test_an_arabic_skill_name_finds_postings_asking_for_that_skill(
    student: TestClient, db_session: Session
) -> None:
    skill = db_session.get(Skill, "databases")
    assert skill is not None and skill.name_ar
    asking = {
        o.title
        for o in all_postings(db_session)
        if any(r.skill_id == "databases" for r in _requirements(db_session, o))
    }

    found = search(student, q=skill.name_ar)

    assert asking and asking <= titles(found)


def test_skill_filter_includes_the_skills_below(student: TestClient, db_session: Session) -> None:
    exact = {
        o.title
        for o in all_postings(db_session)
        if any(r.skill_id == "postgresql" for r in _requirements(db_session, o))
    }
    by_postgres = titles(search(student, skill="postgresql", page_size=50))
    by_databases = titles(search(student, skill="databases", page_size=50))

    assert by_postgres == exact
    assert exact <= by_databases  # PostgreSQL sits under SQL, under databases


def test_location_work_mode_kind_and_language(student: TestClient, db_session: Session) -> None:
    rows = all_postings(db_session)
    paris = search(student, location="paris", page_size=50)
    remote = search(student, work_mode="remote", page_size=50)
    hybrid = search(student, work_mode="hybrid", page_size=50)
    jobs = search(student, kind="job", page_size=50)
    french = search(student, language="fr", page_size=50)

    assert titles(paris) == {o.title for o in rows if o.location and "Paris" in o.location}
    assert all(i["work_mode"] == "remote" for i in remote["items"]) and remote["total"] >= 3
    assert all("hybrid" in (i["location"] or "").lower() for i in hybrid["items"])
    assert titles(jobs) == {o.title for o in rows if o.kind == "job"}
    assert titles(french) == {o.title for o in rows if o.language == "fr"}


def test_filters_combine(student: TestClient) -> None:
    both = search(student, language="fr", q="python", page_size=50)
    assert all(i["language"] == "fr" for i in both["items"])
    assert both["total"] <= search(student, q="python")["total"]


def test_match_category_uses_the_users_own_matches(student: TestClient) -> None:
    assert search(student, category="strong")["total"] == 0  # no matches yet
    assert all(i["category"] is None for i in search(student)["items"])

    matched = student.post("/matches")
    assert matched.status_code == 200, matched.text
    categories = {m["opportunity"]["id"]: m["category"] for m in student.get("/matches").json()}
    for category in ("strong", "partial", "weak"):
        found = search(student, category=category, page_size=50)
        expected = {i for i, c in categories.items() if c == category}
        assert {i["id"] for i in found["items"]} == expected
        assert all(i["category"] == category for i in found["items"])


@pytest.mark.parametrize(
    "params",
    [{"page": 0}, {"page_size": 500}, {"work_mode": "moon"}, {"kind": "gig"}, {"category": "x"}],
)
def test_bad_values_are_refused(student: TestClient, params: dict[str, Any]) -> None:
    assert student.get("/opportunities/search", params=params).status_code == 422


def test_search_needs_a_login(client: TestClient) -> None:
    assert client.get("/opportunities/search").status_code == 401


def _requirements(session: Session, posting: Opportunity) -> list[OpportunityRequirement]:
    return list(
        session.scalars(
            select(OpportunityRequirement).where(
                OpportunityRequirement.opportunity_id == posting.id,
                OpportunityRequirement.kind == "skill",
            )
        )
    )


def test_a_french_skill_name_finds_postings_asking_for_that_skill(
    student: TestClient, db_session: Session
) -> None:
    asking = {
        o.title
        for o in all_postings(db_session)
        if any(r.skill_id == "databases" for r in _requirements(db_session, o))
    }

    found = search(student, q="bases de donnees", page_size=50)

    assert asking and asking <= titles(found)
