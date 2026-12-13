"""Tests for GET /runs/{id} (M5.4): the caller's own run with its timeline; and POST /runs
(M5.7): start a workflow in the background. Needs the test
database. The run is made with a fake agent on a scripted LLM."""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import Plan, PlanStep, agent_runner, run_plan
from app.api.runs import get_background_runs
from app.db.models import AgentRun, User
from app.main import app
from app.services import run_log
from app.services.background_runs import BackgroundRuns
from app.services.workflows import WORKFLOWS
from tests.api.test_profile import error_code, log_in, sign_up
from tests.db.factories import make_run
from tests.llm.fakes import ScriptedProvider
from tests.services.test_background_runs import WAIT, PausingWorkflow


class Best(BaseModel):
    best: str


def stopped_run(session: Session, email: str) -> AgentRun:
    """A saved run whose second step hit the call limit."""
    user = session.scalars(select(User).where(User.email == email)).one()
    run = run_log.start_run(
        session, user_id=user.id, workflow="find_internships", system="multi_agent", language="fr"
    )
    budget = RunBudget(RunLimits(max_llm_calls=1))
    llm = budget.client(ScriptedProvider(['{"action": "final_answer", "answer": {"best": "o1"}}']))
    definition = AgentDefinition(name="matching", instructions="Pick.", answer_model=Best)
    plan = Plan(
        steps=(
            PlanStep(id="first", agent="matching", task="match", expected_schema="best_v1"),
            PlanStep(id="second", agent="matching", task="match", expected_schema="best_v1"),
        )
    )
    result = run_plan(
        plan,
        context={},
        language="fr",
        runners={"matching": agent_runner(definition, llm)},
        sleep=lambda _: None,
        budget=budget,
    )
    run_log.finish_run(session, run, result)
    return run


def test_returns_the_run_and_its_timeline(client: TestClient, db_session: Session) -> None:
    sign_up(client, "owner@example.com")
    run = stopped_run(db_session, "owner@example.com")

    response = client.get(f"/runs/{run.id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(run.id)
    assert body["status"] == "stopped"
    assert body["stop_reason"] == "max_llm_calls"
    assert body["error"] == {"code": "max_llm_calls", "step": "second", "steps": []}
    assert body["llm_calls"] == 1
    assert body["language"] == "fr"
    assert body["finished_at"] is not None
    timeline = body["timeline"]
    assert [m["status"] for m in timeline] == [
        "pending",
        "running",
        "succeeded",
        "pending",
        "running",
        "failed",
    ]
    assert timeline[2]["tokens_in"] == 10
    assert timeline[5]["error_code"] == "max_llm_calls"
    assert set(timeline[0]) == {
        "sequence",
        "task_id",
        "sender",
        "recipient",
        "task",
        "status",
        "attempt",
        "tokens_in",
        "tokens_out",
        "duration_ms",
        "error_code",
        "at",
    }
    # The envelope (context, results: they can quote the CV) isn't sent.
    assert "envelope" not in timeline[0]


def test_another_users_run_is_not_found(client: TestClient, db_session: Session) -> None:
    sign_up(client, "owner@example.com")
    run = stopped_run(db_session, "owner@example.com")
    sign_up(client, "other@example.com")
    log_in(client, "other@example.com")

    response = client.get(f"/runs/{run.id}")
    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_unknown_run_is_not_found(client: TestClient) -> None:
    sign_up(client, "owner@example.com")
    response = client.get(f"/runs/{uuid.uuid4()}")
    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_needs_a_login(client: TestClient) -> None:
    assert client.get(f"/runs/{uuid.uuid4()}").status_code == 401


# --- POST /runs (M5.7) -----------------------------------------------------------------


@dataclass
class Background:
    fake: PausingWorkflow
    runner: BackgroundRuns


@pytest.fixture
def background(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[Background]:
    """POST /runs on a test runner (threads on the test connection) with one workflow,
    `test_workflow`, that pauses in its second step."""
    connection = db_session.connection()
    executor = ThreadPoolExecutor(max_workers=2)
    runner = BackgroundRuns(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), executor
    )
    fake = PausingWorkflow()
    monkeypatch.setitem(WORKFLOWS, "test_workflow", fake.workflow())
    app.dependency_overrides[get_background_runs] = lambda: runner
    yield Background(fake, runner)
    fake.release.set()
    executor.shutdown(wait=True)


def test_post_starts_the_run_in_the_background_and_get_follows_it(
    client: TestClient, background: Background
) -> None:
    sign_up(client, "owner@example.com")

    response = client.post("/runs", json={"workflow": "test_workflow"})
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]

    assert background.fake.reached.wait(WAIT)
    during = client.get(f"/runs/{run_id}").json()
    assert during["status"] == "running"
    assert len(during["timeline"]) == 3  # the first step

    background.fake.release.set()
    background.runner.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    after = client.get(f"/runs/{run_id}").json()
    assert after["status"] == "succeeded"
    assert len(after["timeline"]) == 6


def test_post_while_a_run_is_active_answers_409(client: TestClient, background: Background) -> None:
    sign_up(client, "owner@example.com")
    assert client.post("/runs", json={"workflow": "test_workflow"}).status_code == 202
    assert background.fake.reached.wait(WAIT)

    response = client.post("/runs", json={"workflow": "test_workflow"})
    assert response.status_code == 409
    assert error_code(response) == "run_already_active"


def test_post_over_the_plan_limit_answers_403(
    client: TestClient, background: Background, db_session: Session
) -> None:
    sign_up(client, "owner@example.com")
    user = db_session.scalars(select(User).where(User.email == "owner@example.com")).one()
    for _ in range(3):  # the free plan's AI runs this week (M16.1)
        make_run(db_session, user, status="succeeded")

    response = client.post("/runs", json={"workflow": "test_workflow"})
    assert response.status_code == 403
    detail = response.json()["detail"]
    assert (detail["code"], detail["limit"], detail["max"], detail["used"]) == (
        "plan_limit_reached",
        "agent_runs_per_week",
        3,
        3,
    )
    assert detail["resets_at"]
    plan = client.get("/account/plan").json()
    assert plan["plan"] == "free"
    assert plan["limits"][0] == {
        "limit": "agent_runs_per_week",
        "used": 3,
        "max": 3,
        "resets_at": plan["limits"][0]["resets_at"],
    }


def test_post_with_an_unknown_workflow_answers_404(
    client: TestClient, background: Background
) -> None:
    sign_up(client, "owner@example.com")
    response = client.post("/runs", json={"workflow": "make_coffee"})
    assert response.status_code == 404
    assert error_code(response) == "unknown_workflow"


def test_post_needs_a_login(client: TestClient, background: Background) -> None:
    assert client.post("/runs", json={"workflow": "test_workflow"}).status_code == 401
