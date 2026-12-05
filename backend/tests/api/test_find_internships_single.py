"""End-to-end test of System B's "Find internships" (M8.5): `POST /runs {"workflow":
"find_internships_single"}` runs one agent in the background and ends with the same
report as System C; the matches are saved as the single agent's. Recorded LLM answers,
the real database.
"""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.runs import get_background_runs
from app.main import app
from app.services import workflows
from app.services.background_runs import BackgroundRuns
from app.services.find_internships_workflow import MAX_MATCHES
from app.services.single_agent_workflow import find_internships_single_workflow
from tests.api.test_find_internships import WAIT
from tests.api.test_matches import postings, upload_and_build  # noqa: F401 (fixture)
from tests.api.test_profile import sign_up
from tests.fixtures.llm.recorded_agents import RecordedAgents


@pytest.fixture
def background(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[BackgroundRuns]:
    connection = db_session.connection()
    executor = ThreadPoolExecutor(max_workers=1)
    runner = BackgroundRuns(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), executor
    )
    app.dependency_overrides[get_background_runs] = lambda: runner
    monkeypatch.setitem(
        workflows.WORKFLOWS,
        "find_internships_single",
        find_internships_single_workflow(lambda: RecordedAgents("fr")),
    )
    yield runner
    executor.shutdown(wait=True)


def test_the_single_agent_ends_with_a_valid_report(
    client: TestClient,
    postings: None,  # noqa: F811
    background: BackgroundRuns,
) -> None:
    sign_up(client, "owner@example.com", preferred_language="fr")
    upload_and_build(client)

    response = client.post("/runs", json={"workflow": "find_internships_single"})

    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "succeeded", run
    assert run["system"] == "single_agent"
    assert {m["recipient"] for m in run["timeline"]} <= {"single_agent", "orchestrator"}
    report = run["result"]
    assert report["language"] == "fr"
    assert len(report["matches"]) == MAX_MATCHES
    first = report["matches"][0]
    assert first["headline"].startswith("Votre CV")
    detail = client.get(f"/matches/{first['opportunity_id']}").json()
    assert detail["produced_by"] == "single_agent"
    assert detail["agent_run_id"] == run_id
    # M11.10: the match adds each next step's self-test when read (none loaded here).
    assert detail["recommendations"] == [
        {**r, "self_test_id": None} for r in first["recommendations"]
    ]
