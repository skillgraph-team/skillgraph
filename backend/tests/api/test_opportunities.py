"""Tests for the postings endpoints (M7.1).

GET /opportunities       → 200 the loaded postings, newest first, without their text
GET /opportunities/{id}  → 200 one posting with its full text and its requirements
                           (M7.2); unknown id → 404
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.opportunities.extract import extract_with_rules
from app.opportunities.seed import SEED_FILE, load_seed, read_seed
from app.skills.index import load_index
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import error_code, sign_up


@pytest.fixture
def loaded(db_session: Session) -> int:
    postings = read_seed(SEED_FILE)
    load_seed(db_session, postings)
    db_session.flush()
    return len(postings)


@pytest.fixture
def student(client: TestClient) -> TestClient:
    sign_up(client, "student@example.com")
    return client


def test_list_returns_every_loaded_posting_newest_first(student: TestClient, loaded: int) -> None:
    response = student.get("/opportunities")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == loaded
    dates = [item["posted_on"] for item in items]
    assert dates == sorted(dates, reverse=True)
    assert set(items[0]) == {
        "id",
        "title",
        "organization",
        "kind",
        "location",
        "language",
        "url",
        "posted_on",
    }


def test_detail_has_the_full_text_in_its_own_language(student: TestClient, loaded: int) -> None:
    french = next(i for i in student.get("/opportunities").json() if i["language"] == "fr")
    response = student.get(f"/opportunities/{french['id']}")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == french["title"]
    assert "Profil" in body["description"]


def test_detail_lists_the_requirements_of_each_system(
    student: TestClient, db_session: Session, loaded: int
) -> None:
    load_taxonomy(db_session)
    extract_with_rules(db_session, load_index(db_session))
    first = student.get("/opportunities").json()[0]
    body = student.get(f"/opportunities/{first['id']}").json()
    assert body["requirements"], "the rules found requirements"
    assert set(body["requirements"][0]) == {
        "kind",
        "skill_id",
        "importance",
        "raw_text",
        "min_years",
        "produced_by",
    }
    assert {r["produced_by"] for r in body["requirements"]} == {"rules"}


def test_a_posting_with_no_requirements_yet_has_an_empty_list(
    student: TestClient, loaded: int
) -> None:
    first = student.get("/opportunities").json()[0]
    assert student.get(f"/opportunities/{first['id']}").json()["requirements"] == []


def test_unknown_posting_is_404(student: TestClient, loaded: int) -> None:
    response = student.get(f"/opportunities/{uuid.uuid4()}")
    assert response.status_code == 404 and error_code(response) == "not_found"


def test_postings_need_a_logged_in_user(client: TestClient, loaded: int) -> None:
    assert client.get("/opportunities").status_code == 401
