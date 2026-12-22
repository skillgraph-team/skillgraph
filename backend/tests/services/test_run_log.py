"""Tests for the run log service (M5.4): a finished plan is saved as one `agent_runs` row
and one `agent_messages` row per message copy, and a run that hit a limit says why.
Needs the test database. The agents are fakes on a scripted LLM."""

import uuid

import pytest
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.messages import AgentName
from app.agents.runtime.orchestrator import Plan, PlanResult, PlanStep, agent_runner, run_plan
from app.db.models import AgentMessage as AgentMessageRow
from app.db.models import AgentRun, User
from app.llm.errors import ProviderUnavailableError
from app.services import run_log
from tests.db.factories import make_user
from tests.llm.fakes import ScriptedProvider


class Best(BaseModel):
    best: str


def final(best: str) -> str:
    return '{"action": "final_answer", "answer": {"best": "' + best + '"}}'


def step(step_id: str, agent: AgentName, *, optional: bool = False) -> PlanStep:
    return PlanStep(
        id=step_id,
        agent=agent,
        task=f"do_{step_id}",
        expected_schema=f"{step_id}_v1",
        optional=optional,
    )


def run_two_steps(script: list[str | Exception], limits: RunLimits | None = None) -> PlanResult:
    budget = RunBudget(limits)
    llm = budget.client(ScriptedProvider(script))

    def runner(name: AgentName):  # type: ignore[no-untyped-def]
        return agent_runner(
            AgentDefinition(name=name, instructions="Pick.", answer_model=Best), llm
        )

    return run_plan(
        Plan(steps=(step("matches", "matching"), step("advice", "development", optional=True))),
        context={"note": "hi"},
        language="fr",
        runners={"matching": runner("matching"), "development": runner("development")},
        sleep=lambda _: None,
        budget=budget,
    )


@pytest.fixture
def user(db_session: Session) -> User:
    return make_user(db_session)


def saved_messages(session: Session, run: AgentRun) -> list[AgentMessageRow]:
    return list(
        session.scalars(
            select(AgentMessageRow)
            .where(AgentMessageRow.run_id == run.id)
            .order_by(AgentMessageRow.sequence)
        )
    )


def test_a_run_that_exceeds_its_limit_is_saved_as_stopped_with_the_reason(
    db_session: Session, user: User
) -> None:
    run = run_log.start_run(
        db_session,
        user_id=user.id,
        workflow="find_internships",
        system="multi_agent",
        language="fr",
    )
    assert run.status == "running"

    result = run_two_steps([final("o1"), final("o2")], RunLimits(max_llm_calls=1))
    run_log.finish_run(db_session, run, result)
    db_session.expire_all()

    saved = db_session.get(AgentRun, run.id)
    assert saved is not None
    assert saved.status == "stopped"
    assert saved.stop_reason == "max_llm_calls"
    assert saved.error == {"code": "max_llm_calls", "step": "advice"}
    assert saved.llm_calls == 1
    assert saved.finished_at is not None
    last = saved_messages(db_session, saved)[-1]
    assert last.recipient == "development"
    assert last.status == "failed"
    assert last.envelope["error"]["code"] == "max_llm_calls"


def test_every_message_copy_is_saved_in_order_with_its_usage(
    db_session: Session, user: User
) -> None:
    run = run_log.start_run(
        db_session,
        user_id=user.id,
        workflow="find_internships",
        system="multi_agent",
        language="fr",
    )
    unavailable = ProviderUnavailableError("gemini", "rate_limited")
    result = run_two_steps([unavailable, final("o1"), final("o2")])
    run_log.finish_run(db_session, run, result)

    rows = saved_messages(db_session, run)
    assert [r.sequence for r in rows] == list(range(1, len(rows) + 1))
    assert [(r.recipient, r.status, r.attempt) for r in rows] == [
        ("matching", "pending", 1),
        ("matching", "running", 1),
        ("matching", "retrying", 1),
        ("matching", "running", 2),
        ("matching", "succeeded", 2),
        ("development", "pending", 1),
        ("development", "running", 1),
        ("development", "succeeded", 1),
    ]
    assert all(r.sender == "orchestrator" for r in rows)
    assert all(r.parent_task_id == result.run_id for r in rows)
    # Tokens and time go on the copy that closes an attempt.
    assert [(r.tokens_in, r.tokens_out) for r in rows if r.status == "succeeded"] == [
        (10, 5),
        (10, 5),
    ]
    assert rows[2].tokens_in == 0
    assert rows[2].duration_ms is not None
    assert rows[0].duration_ms is None
    assert rows[4].envelope["result"] == {"best": "o1"}
    # The context is the same in every copy: only a task's first row keeps it (T-454).
    assert [r.sequence for r in rows if "context" in r.envelope] == [1, 6]
    assert rows[0].envelope["context"] == {"note": "hi"}

    assert run.status == "succeeded"
    assert run.stop_reason is None
    assert run.error is None
    assert (run.llm_calls, run.tokens_in, run.tokens_out) == (3, 20, 10)


def test_a_partial_run_is_saved_as_succeeded_with_the_failed_optional_steps(
    db_session: Session, user: User
) -> None:
    run = run_log.start_run(
        db_session, user_id=None, workflow="find_internships", system="multi_agent", language="en"
    )
    result = run_two_steps([final("o1")] + ["nonsense", "still nonsense"] * 3)
    assert result.status == "partial"
    run_log.finish_run(db_session, run, result)

    assert run.status == "succeeded"
    assert run.stop_reason is None
    assert run.error == {"code": "optional_steps_failed", "steps": ["advice"]}


def test_a_failed_run_names_the_step_and_its_error(db_session: Session, user: User) -> None:
    run = run_log.start_run(
        db_session, user_id=user.id, workflow="build_profile", system="multi_agent", language="en"
    )
    result = run_two_steps(["nonsense", "still nonsense"] * 3)
    run_log.finish_run(db_session, run, result)

    assert run.status == "failed"
    assert run.stop_reason == "step_failed"
    assert run.error == {"code": "agent_invalid_answer", "step": "matches"}


def test_get_run_returns_the_timeline_of_the_users_own_run(db_session: Session, user: User) -> None:
    run = run_log.start_run(
        db_session,
        user_id=user.id,
        workflow="find_internships",
        system="multi_agent",
        language="fr",
    )
    run_log.finish_run(db_session, run, run_two_steps([final("o1"), final("o2")]))

    view = run_log.get_run(db_session, user, run.id)
    assert view.status == "succeeded"
    assert view.workflow == "find_internships"
    assert len(view.timeline) == 6
    first = view.timeline[0]
    assert (first.sequence, first.recipient, first.task, first.status) == (
        1,
        "matching",
        "do_matches",
        "pending",
    )
    assert view.timeline[2].tokens_in == 10
    assert view.timeline[2].error_code is None


def test_get_run_hides_other_users_runs_and_unknown_ids(db_session: Session, user: User) -> None:
    other = make_user(db_session, email="other@example.com")
    theirs = run_log.start_run(
        db_session, user_id=other.id, workflow="build_profile", system="multi_agent", language="en"
    )
    evaluation = run_log.start_run(
        db_session, user_id=None, workflow="build_profile", system="multi_agent", language="en"
    )
    for run_id in (theirs.id, evaluation.id, uuid.uuid4()):
        with pytest.raises(run_log.RunNotFoundError):
            run_log.get_run(db_session, user, run_id)


def test_a_running_run_has_no_finish_time_yet(db_session: Session, user: User) -> None:
    run = run_log.start_run(
        db_session, user_id=user.id, workflow="build_profile", system="multi_agent", language="ar"
    )
    view = run_log.get_run(db_session, user, run.id)
    assert view.status == "running"
    assert view.finished_at is None
    assert view.timeline == []
