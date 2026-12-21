"""Tests for the production entry point (app/web.py, M10.1, D-008): one address serves
the API under `/api` and the built website at every other path, as the dev proxy does."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.web import create_web_app


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>SkillGraph</html>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return tmp_path


def client(site: Path) -> TestClient:
    return TestClient(create_web_app(site))  # no `with`: startup needs no database here


def test_the_api_answers_under_api(site: Path) -> None:
    response = client(site).get("/api/openapi.json")
    assert response.status_code == 200
    assert "/auth/login" in response.json()["paths"]


def test_an_unknown_api_path_is_an_api_404_not_the_website(site: Path) -> None:
    response = client(site).get("/api/no-such-endpoint")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


@pytest.mark.parametrize("path", ["/", "/skills", "/runs/123", "/health"])
def test_website_pages_get_the_app_page(site: Path, path: str) -> None:
    # The website's own routes (including its /health status page) are handled in the
    # browser: the server sends the same page for all of them.
    response = client(site).get(path)
    assert response.status_code == 200
    assert "SkillGraph" in response.text


def test_website_pages_answer_head_requests_without_a_body(site: Path) -> None:
    # The keep-awake job (docs/deploy.md) sends HEAD: a sleeping Render service wakes for
    # it, and a reply with no body never goes over the job's size limit.
    response = client(site).head("/")
    assert response.status_code == 200
    assert response.content == b""


def test_built_files_are_served_as_they_are(site: Path) -> None:
    web = client(site)
    assert web.get("/assets/app.js").text == "console.log(1)"
    assert web.get("/favicon.svg").text == "<svg/>"


def test_files_outside_the_website_folder_are_never_served(site: Path) -> None:
    (site.parent / "secret.txt").write_text("no", encoding="utf-8")
    response = client(site).get("/..%2Fsecret.txt")
    assert response.text != "no"
    assert "SkillGraph" in response.text


def test_without_a_built_website_the_api_still_works(tmp_path: Path) -> None:
    web = client(tmp_path / "missing")
    assert web.get("/api/openapi.json").status_code == 200
    assert web.get("/").status_code == 404


def test_every_answer_carries_the_security_headers(site: Path) -> None:
    """Audit fix: reset and verify links carry a token in the address; without
    `Referrer-Policy` it could leak to a site the page links to."""
    for path in ("/", "/assets/app.js", "/api/health-not-a-route"):
        headers = client(site).get(path).headers
        assert headers["referrer-policy"] == "no-referrer"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
