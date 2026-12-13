"""The whole student journey, end to end (M8.6), once in each language: sign up → upload a
CV → import GitHub → build the profile with the agents → match with the rules → "Find
internships" with the agents → the report.

Everything is real except the outside world: the database is the test database, GitHub
is the saved fake (tests/fixtures/github), and the LLM gives recorded answers by task
(`RecordedAgents`, tests/fixtures/llm/recorded_agents.py), written in the user's language.
Runs in CI with the rest of the backend tests. CVs are English or French (Arabic is the
interface language only): the Arabic user uploads the English CV.
"""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.runs import get_background_runs
from app.main import app
from app.services import workflows
from app.services.background_runs import BackgroundRuns
from app.services.build_profile_workflow import build_profile_workflow
from app.services.find_internships_workflow import MAX_MATCHES, find_internships_workflow
from tests.api.test_github import fake_github, give_consent, import_github  # noqa: F401
from tests.api.test_matches import postings  # noqa: F401 (fixture)
from tests.api.test_profile import sign_up
from tests.fixtures.github.fake_github import FakeGitHub
from tests.fixtures.llm.recorded_agents import SENTENCES, RecordedAgents

CVS = Path(__file__).resolve().parents[1] / "fixtures" / "cv"
WAIT = 60.0
JOURNEYS = [("en", "cv_en.pdf"), ("fr", "cv_fr.pdf"), ("ar", "cv_en.pdf")]


@pytest.fixture
def runs(db_session: Session) -> Iterator[BackgroundRuns]:
    """Background runs on a thread sharing the test connection."""
    connection = db_session.connection()
    executor = ThreadPoolExecutor(max_workers=1)
    runner = BackgroundRuns(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), executor
    )
    app.dependency_overrides[get_background_runs] = lambda: runner
    yield runner
    executor.shutdown(wait=True)


def run_to_the_end(client: TestClient, runs: BackgroundRuns, workflow: str) -> dict:  # type: ignore[type-arg]
    response = client.post("/runs", json={"workflow": workflow})
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    runs.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "succeeded", run
    return run  # type: ignore[no-any-return]


@pytest.mark.parametrize(("language", "cv"), JOURNEYS)
def test_the_student_journey_from_sign_up_to_the_report(
    language: str,
    cv: str,
    client: TestClient,
    postings: None,  # noqa: F811
    fake_github: FakeGitHub,  # noqa: F811
    runs: BackgroundRuns,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = RecordedAgents(language)
    monkeypatch.setitem(workflows.WORKFLOWS, "build_profile", build_profile_workflow(lambda: llm))
    monkeypatch.setitem(
        workflows.WORKFLOWS, "find_internships", find_internships_workflow(lambda: llm)
    )

    # 1. Sign up, in this language.
    sign_up(client, "student@example.com", preferred_language=language)

    # 2. Upload a CV.
    with (CVS / cv).open("rb") as f:
        uploaded = client.post("/sources/cv", files={"file": (cv, f, "application/pdf")})
    assert uploaded.status_code == 201, uploaded.text

    # 3. Import GitHub (after consent).
    give_consent(client)
    imported = import_github(client)
    assert imported.status_code < 300, imported.text
    kinds = {s["kind"] for s in client.get("/sources").json()}
    assert kinds == {"cv", "github_repo"}

    # 4. Build the profile with the agents: every skill has a status and its evidence.
    built = run_to_the_end(client, runs, "build_profile")
    assert built["language"] == language
    skills = client.get("/skills").json()
    assert skills, "the profile has skills"
    assert {s["produced_by"] for s in skills} == {"multi_agent"}
    # The run's changes are in the profile history, grouped under its id (M12.7).
    history = client.get("/profile/history", params={"page_size": 50}).json()["items"]
    assert history and built["id"] in {h["build_id"] for h in history}
    # The agents' sentences are in the run's language; the screen marks them with it (#142).
    assert {s["agent_language"] for s in skills} == {language}
    assert all(s["evidence"] and s["status"] and s["confidence"] for s in skills)
    evidence_types = {e["type"] for s in skills for e in s["evidence"]}
    assert any(t.startswith("cv_") for t in evidence_types)
    assert any(t.startswith("repo_") for t in evidence_types)

    # 5. Match with every posting (the rules, instant).
    matches = client.post("/matches").json()
    assert matches and {m["produced_by"] for m in matches} == {"rules"}

    # 6. Find internships with the agents, then the report.
    found = run_to_the_end(client, runs, "find_internships")
    recipients = {m["recipient"] for m in found["timeline"]}
    assert {"opportunity", "matching", "development"} <= recipients
    report = client.get("/report").json()
    assert report["run"]["id"] == found["id"]
    body = report["report"]
    assert body["language"] == language
    assert len(body["matches"]) == MAX_MATCHES
    words = SENTENCES[language]
    for match in body["matches"]:
        assert match["headline"] == words["headline"]  # written in the user's language
        for rec in match["recommendations"]:
            assert set(rec["names"]) == {"en", "fr", "ar"}
            assert rec["project_idea"] in (words["project_idea"], None)
            assert all(r["url"].startswith("https://") for r in rec["resources"])
    assert any(m["recommendations"] for m in body["matches"])

    # The matches it made are saved, with their next steps and the run's id.
    first = body["matches"][0]
    detail = client.get(f"/matches/{first['opportunity']['id']}").json()
    assert detail["produced_by"] == "multi_agent"
    assert detail["agent_run_id"] == found["id"]
    assert detail["language"] == language
    assert [r["skill_id"] for r in detail["recommendations"]] == [
        r["skill_id"] for r in first["recommendations"]
    ]
