"""End-to-end test of "Find internships" (M8.3): one `POST /runs {"workflow":
"find_internships"}` starts the whole workflow in the background, `GET /runs/{id}` follows
it and ends with the combined report, and the matches it made are saved with their next
steps. Recorded LLM answers (`RecordedAgents`, by task), the real database, a French user
with an English CV.
"""

import threading
import uuid
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.runs import get_background_runs
from app.db.models import AgentMessage, Match, OpportunityRequirement, User
from app.llm.types import ChatMessage, Reply
from app.main import app
from app.services import workflows
from app.services.background_runs import BackgroundRuns
from app.services.find_internships_workflow import MAX_MATCHES, find_internships_workflow
from app.services.run_privacy import forget_runs
from tests.api.test_matches import postings, upload_and_build  # noqa: F401, F811 (fixture)
from tests.api.test_profile import sign_up
from tests.fixtures.llm.recorded_agents import RecordedAgents

WAIT = 30.0


@pytest.fixture
def background(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[BackgroundRuns]:
    """Runs on a thread sharing the test connection; the workflow answers in French."""
    connection = db_session.connection()
    executor = ThreadPoolExecutor(max_workers=1)
    runner = BackgroundRuns(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), executor
    )
    app.dependency_overrides[get_background_runs] = lambda: runner
    monkeypatch.setitem(
        workflows.WORKFLOWS,
        "find_internships",
        find_internships_workflow(lambda: RecordedAgents("fr")),
    )
    yield runner
    executor.shutdown(wait=True)


def test_find_internships_ends_with_a_full_report(
    client: TestClient,
    postings: None,  # noqa: F811
    background: BackgroundRuns,
    db_session: Session,
) -> None:
    sign_up(client, "owner@example.com", preferred_language="fr")
    upload_and_build(client)

    response = client.post("/runs", json={"workflow": "find_internships"})

    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "succeeded", run
    assert run["workflow"] == "find_internships"
    assert run["system"] == "multi_agent"
    assert run["language"] == "fr"
    recipients = {m["recipient"] for m in run["timeline"]}
    assert {"opportunity", "matching", "development"} <= recipients

    report = run["result"]
    assert report["language"] == "fr"
    assert report["read_by_agent"], "the Opportunity Agent read the best-ranked postings"
    assert len(report["matches"]) == MAX_MATCHES
    for match in report["matches"]:
        assert match["explained_by"] == "agent"
        assert match["headline"].startswith("Votre CV")
        gap_ids = [g["skill_id"] for g in match["gaps"]]
        assert [r["skill_id"] for r in match["recommendations"]] == gap_ids[:5]
        for rec in match["recommendations"]:
            assert rec["written_by"] == "agent"
            assert all(r["url"].startswith("https://") for r in rec["resources"])

    # each match is saved with its next steps and the run's id
    first = report["matches"][0]
    detail = client.get(f"/matches/{first['opportunity_id']}").json()
    assert detail["produced_by"] == "multi_agent"
    assert detail["agent_run_id"] == run_id
    assert detail["language"] == "fr"
    # M11.10: the match adds each next step's self-test when read (none loaded here).
    assert detail["recommendations"] == [
        {**r, "self_test_id": None} for r in first["recommendations"]
    ]
    # the postings the agent read keep its requirements for the next runs
    read = select(func.count()).where(OpportunityRequirement.produced_by == "multi_agent")
    assert db_session.scalar(read)


def test_a_user_without_skills_gets_next_steps_for_every_top_gap(
    client: TestClient,
    postings: None,  # noqa: F811
    background: BackgroundRuns,
) -> None:
    sign_up(client, "owner@example.com")
    run_id = client.post("/runs", json={"workflow": "find_internships"}).json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "succeeded", run
    for match in run["result"]["matches"]:
        assert all(g["kind"] == "missing" for g in match["gaps"])
        assert len(match["recommendations"]) == min(len(match["gaps"]), 5)


def test_nothing_is_saved_if_the_user_removes_their_github_data_meanwhile(
    client: TestClient,
    postings: None,  # noqa: F811
    background: BackgroundRuns,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M18.4: what the agents wrote may quote a repo that is gone."""
    sign_up(client, "owner@example.com", preferred_language="fr")
    upload_and_build(client)
    answer, done = RecordedAgents.complete, threading.Lock()

    def interrupted(self: RecordedAgents, messages: Sequence[ChatMessage]) -> Reply:
        if done.acquire(blocking=False):
            with background._session_factory() as session:
                user = session.scalars(select(User)).one()
                forget_runs(session, user, since=user.created_at)
                session.commit()
        return answer(self, messages)

    monkeypatch.setattr(RecordedAgents, "complete", interrupted)
    run_id = client.post("/runs", json={"workflow": "find_internships"}).json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)

    run = client.get(f"/runs/{run_id}").json()
    assert (run["status"], run["result"]) == ("succeeded", None)
    db_session.expire_all()
    assert db_session.scalars(select(Match).where(Match.agent_run_id.is_not(None))).all() == []
    envelopes = db_session.scalars(select(AgentMessage.envelope)).all()
    assert envelopes and not any(e.get("context") or e.get("result") for e in envelopes)
    assert client.get("/report").json()["report"] is None
