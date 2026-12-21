"""Portfolio website import (M12.4, D-043). Needs the test database. No network: the
fetcher answers from the saved pages in tests/fixtures/portfolio/ (all made up).
"""

from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.portfolio import get_portfolio_fetcher
from app.ingestion.safe_fetch import SafeFetcher
from app.main import app
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import log_in, sign_up

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "portfolio"
PAGES = {"/": "home_en.html", "/projects": "projects_en.html"}
EMAIL = "portfolio-student@example.com"


def handler(request: httpx.Request) -> httpx.Response:
    if request.headers["host"] == "down.example":
        return httpx.Response(503)
    if request.url.path == "/robots.txt":
        robots = (
            "User-agent: *\nDisallow: /\n" if request.headers["host"] == "closed.example" else ""
        )
        return httpx.Response(200, text=robots)
    name = PAGES.get(request.url.path)
    if name is None:
        return httpx.Response(404)
    text = (FIXTURES / name).read_text(encoding="utf-8")
    return httpx.Response(200, headers={"content-type": "text/html"}, text=text)


@pytest.fixture
def student(client: TestClient, db_session: Session) -> Iterator[TestClient]:
    load_taxonomy(db_session)
    fake = SafeFetcher(
        httpx.Client(transport=httpx.MockTransport(handler)),
        resolve=lambda host: {"localhost.example": ["127.0.0.1"]}.get(host, ["93.184.216.34"]),
    )
    app.dependency_overrides[get_portfolio_fetcher] = lambda: fake
    sign_up(client, EMAIL)
    log_in(client, EMAIL)
    try:
        yield client
    finally:
        app.dependency_overrides.pop(get_portfolio_fetcher, None)


def agree(client: TestClient) -> None:
    assert client.put("/profile/portfolio-consent").status_code == 200


def import_site(client: TestClient, url: str) -> httpx.Response:
    return client.post("/sources/portfolio", json={"url": url})


def test_needs_consent_first(student: TestClient) -> None:
    assert student.get("/profile/portfolio-consent").json() == {"consented_at": None}
    response = import_site(student, "https://sam.example/")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "portfolio_consent_required"


def test_import_gives_portfolio_evidence(student: TestClient) -> None:
    agree(student)
    response = import_site(student, "https://sam.example/")
    assert response.status_code == 200, response.text
    source = response.json()
    assert source["kind"] == "portfolio"
    assert source["title"] == "Sam Example · Portfolio"
    assert [p["url"] for p in source["details"]["pages"]] == [
        "https://sam.example/",
        "https://sam.example/projects",
    ]
    assert [s["kind"] for s in student.get("/sources").json()] == ["portfolio"]

    built = student.post("/skills/build").json()
    react = next(skill for skill in built if skill["skill_id"] == "react")
    assert react["status"] == "demonstrated"
    assert {e["type"] for e in react["evidence"]} == {"portfolio_project"}


def test_importing_again_keeps_one_source(student: TestClient) -> None:
    agree(student)
    first = import_site(student, "https://sam.example/").json()
    second = import_site(student, "https://sam.example/").json()
    assert first["id"] == second["id"]


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1/", "http://localhost.example/", "http://10.0.0.1/", "file:///etc/passwd"],
)
def test_private_addresses_are_refused(student: TestClient, url: str) -> None:
    agree(student)
    response = import_site(student, url)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "portfolio_address_refused"


def test_robots_txt_and_unreachable_sites(student: TestClient) -> None:
    agree(student)
    closed = import_site(student, "https://closed.example/")
    assert (closed.status_code, closed.json()["detail"]["code"]) == (
        422,
        "portfolio_robots_disallowed",
    )
    down = import_site(student, "https://down.example/")
    assert (down.status_code, down.json()["detail"]["code"]) == (502, "portfolio_unreachable")
    assert student.get("/sources").json() == []


def test_withdrawing_consent_deletes_the_portfolio(student: TestClient) -> None:
    agree(student)
    import_site(student, "https://sam.example/")
    student.post("/skills/build")
    assert student.delete("/profile/portfolio-consent").status_code == 204
    assert student.get("/sources").json() == []
    assert student.get("/skills").json() == []
