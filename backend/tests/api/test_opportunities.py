"""Tests for the postings endpoints (M7.1).

GET /opportunities       → 200 the loaded postings, newest first, without their text
GET /opportunities/{id}  → 200 one posting with its full text; unknown id → 404
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.opportunities.seed import SEED_FILE, load_seed, read_seed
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


def test_unknown_posting_is_404(student: TestClient, loaded: int) -> None:
    response = student.get(f"/opportunities/{uuid.uuid4()}")
    assert response.status_code == 404 and error_code(response) == "not_found"


def test_postings_need_a_logged_in_user(client: TestClient, loaded: int) -> None:
    assert client.get("/opportunities").status_code == 401
