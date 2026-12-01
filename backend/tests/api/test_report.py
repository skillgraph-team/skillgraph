"""Tests for `GET /report` (M8.4): the user's latest "Find internships" run, how far it got,
and its report with every skill's names in en / fr / ar and each posting's details, for
the report page and the dashboard.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import User
from app.services import run_log
from app.services.background_runs import BackgroundRuns
from tests.api.test_find_internships import WAIT, background  # noqa: F401 (fixture)
from tests.api.test_matches import postings, upload_and_build  # noqa: F401 (fixture)
from tests.api.test_profile import error_code, log_in, sign_up


def start_run(session: Session, email: str, workflow: str) -> uuid.UUID:
    """A `running` run saved directly, as if a run had just started."""
    user = session.query(User).filter_by(email=email).one()
    run = run_log.start_run(
        session, user_id=user.id, workflow=workflow, system="multi_agent", language="en"
    )
    session.flush()
    return run.id


def test_no_report_yet_is_not_found(client: TestClient) -> None:
    sign_up(client, "owner@example.com")
    response = client.get("/report")
    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_the_latest_run_gives_the_report_with_names(
    client: TestClient,
    postings: None,  # noqa: F811
    background: BackgroundRuns,  # noqa: F811
) -> None:
    sign_up(client, "owner@example.com", preferred_language="fr")
    upload_and_build(client)
    run_id = client.post("/runs", json={"workflow": "find_internships"}).json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)

    response = client.get("/report")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["run"]["id"] == run_id
    assert body["run"]["status"] == "succeeded"
    assert body["run"]["language"] == "fr"
    assert body["run"]["finished_at"]
    assert {"opportunity", "matching", "development"} <= set(body["run"]["agents_reached"])
    report = body["report"]
    assert report["language"] == "fr"
    assert report["postings_considered"] > 0
    assert report["read_by_agent"] > 0
    assert len(report["matches"]) == 3
    match = report["matches"][0]
    assert set(match["opportunity"]) >= {"id", "title", "organization", "url", "language"}
    assert match["headline"].startswith("Votre CV")
    gap = match["gaps"][0]
    assert set(gap["names"]) == {"en", "fr", "ar"}
    recommendation = match["recommendations"][0]
    assert recommendation["skill_id"] == gap["skill_id"]
    assert recommendation["names"] == gap["names"]
    assert recommendation["resources"][0]["url"].startswith("https://")


def test_a_running_run_has_no_report_yet(client: TestClient, db_session: Session) -> None:
    sign_up(client, "owner@example.com")
    run_id = start_run(db_session, "owner@example.com", "find_internships")
    body = client.get("/report").json()
    assert body["run"]["id"] == str(run_id)
    assert body["run"]["status"] == "running"
    assert body["run"]["finished_at"] is None
    assert body["run"]["agents_reached"] == []
    assert body["report"] is None


def test_other_workflows_and_other_users_runs_are_not_the_report(
    client: TestClient, db_session: Session
) -> None:
    sign_up(client, "other@example.com")
    start_run(db_session, "other@example.com", "find_internships")
    sign_up(client, "owner@example.com")
    log_in(client, "owner@example.com")
    start_run(db_session, "owner@example.com", "build_profile")
    assert client.get("/report").status_code == 404


def test_the_report_needs_a_login(client: TestClient) -> None:
    assert client.get("/report").status_code == 401
