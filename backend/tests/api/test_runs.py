"""Tests for GET /runs/{id} (M5.4): the caller's own run with its timeline. Needs the test
database. The run is made with a fake agent on a scripted LLM."""

import uuid

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import Plan, PlanStep, agent_runner, run_plan
from app.db.models import AgentRun, User
from app.services import run_log
from tests.api.test_profile import error_code, log_in, sign_up
from tests.llm.fakes import ScriptedProvider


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
