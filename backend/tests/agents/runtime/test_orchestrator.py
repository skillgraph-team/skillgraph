"""Tests for the orchestrator (M5.3). Agents are fakes that follow a script (an answer,
or an error to raise), so each test says exactly what happens at each attempt. Waits are
recorded instead of slept."""

from collections.abc import Sequence

import pytest
from pydantic import BaseModel, JsonValue, ValidationError

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.errors import (
    AgentInvalidAnswerError,
    AgentToolError,
)
from app.agents.runtime.messages import AgentMessage, AgentName
from app.agents.runtime.orchestrator import (
    Plan,
    PlanResult,
    PlanStep,
    RetryPolicy,
    agent_runner,
    run_plan,
)
from app.llm.client import LLMClient
from app.llm.errors import ProviderUnavailableError
from tests.llm.fakes import ScriptedProvider

Outcome = dict[str, JsonValue] | Exception


class FakeAgent:
    """Answers (or raises) from a script, one entry per attempt, and keeps every message."""

    def __init__(self, *script: Outcome, log: list[AgentName] | None = None) -> None:
        self._script = list(script)
        self._log = log
        self.received: list[AgentMessage] = []

    def __call__(self, message: AgentMessage) -> dict[str, JsonValue]:
        self.received.append(message)
        if self._log is not None:
            self._log.append(message.recipient)
        if not self._script:
            raise AssertionError("agent called more often than the script allows")
        step = self._script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


class Waits:
    def __init__(self) -> None:
        self.seconds: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


def unavailable() -> ProviderUnavailableError:
    return ProviderUnavailableError("gemini", "rate_limited")


def step(
    step_id: str,
    agent: AgentName,
    *,
    needs: Sequence[str] = (),
    optional: bool = False,
) -> PlanStep:
    return PlanStep(
        id=step_id,
        agent=agent,
        task=f"do_{step_id}",
        expected_schema=f"{step_id}_v1",
        needs=tuple(needs),
        optional=optional,
    )


INTERNSHIPS = Plan(
    steps=(
        step("opportunities", "opportunity"),
        step("matches", "matching", needs=["opportunities"]),
        step("questionable", "evidence", needs=["matches"], optional=True),
        step("advice", "development", needs=["matches"], optional=True),
    )
)


def run(
    plan: Plan,
    runners: dict[AgentName, FakeAgent],
    waits: Waits | None = None,
    retry: RetryPolicy | None = None,
) -> PlanResult:
    return run_plan(
        plan,
        context={"user_language": "fr"},
        language="fr",
        runners=runners,
        sleep=waits or Waits(),
        retry=retry or RetryPolicy(),
    )


# --- success ---------------------------------------------------------------------------


def test_all_steps_succeed_in_order_and_pass_results_along() -> None:
    calls: list[AgentName] = []
    runners: dict[AgentName, FakeAgent] = {
        "opportunity": FakeAgent({"ids": ["o1", "o2"]}, log=calls),
        "matching": FakeAgent({"best": "o1"}, log=calls),
        "evidence": FakeAgent({"checked": 2}, log=calls),
        "development": FakeAgent({"advice": ["learn sql"]}, log=calls),
    }

    result = run(INTERNSHIPS, runners)

    assert result.status == "succeeded"
    assert calls == ["opportunity", "matching", "evidence", "development"]
    assert result.results == {
        "opportunities": {"ids": ["o1", "o2"]},
        "matches": {"best": "o1"},
        "questionable": {"checked": 2},
        "advice": {"advice": ["learn sql"]},
    }
    assert result.failed_optional == []

    # The matching step got the request context and only the results it needs.
    sent = runners["matching"].received[0]
    assert sent.context == {
        "user_language": "fr",
        "from_steps": {"opportunities": {"ids": ["o1", "o2"]}},
    }
    assert sent.sender == "orchestrator"
    assert sent.recipient == "matching"
    assert sent.task == "do_matches"
    assert sent.expected_schema == "matches_v1"
    assert sent.language == "fr"
    assert sent.status == "running"
    assert sent.parent_task_id == result.run_id
    # The first step needs nothing: no from_steps key.
    assert runners["opportunity"].received[0].context == {"user_language": "fr"}


def test_each_step_keeps_its_message_history_in_the_envelope_format() -> None:
    runners = {"opportunity": FakeAgent({"ids": []})}
    result = run(Plan(steps=(step("opportunities", "opportunity"),)), runners)

    history = result.steps[0].messages
    assert [m.status for m in history] == ["pending", "running", "succeeded"]
    assert len({m.task_id for m in history}) == 1
    assert history[-1].result == {"ids": []}
    assert result.steps[0].attempts == 1


# --- retry then success ----------------------------------------------------------------


def test_retry_then_success_waits_longer_each_time() -> None:
    waits = Waits()
    runners = {"opportunity": FakeAgent(unavailable(), unavailable(), {"ids": ["o1"]})}
    result = run(Plan(steps=(step("opportunities", "opportunity"),)), runners, waits)

    assert result.status == "succeeded"
    assert result.results["opportunities"] == {"ids": ["o1"]}
    assert waits.seconds == [1.0, 2.0]
    outcome = result.steps[0]
    assert outcome.attempts == 3
    assert [m.status for m in outcome.messages] == [
        "pending",
        "running",
        "retrying",
        "running",
        "retrying",
        "running",
        "succeeded",
    ]
    assert outcome.messages[2].error is not None
    assert outcome.messages[2].error.code == "llm_unavailable"
    assert outcome.messages[2].error.retryable is True
    assert [m.attempt for m in runners["opportunity"].received] == [1, 2, 3]


def test_invalid_answer_is_retried() -> None:
    runners = {
        "opportunity": FakeAgent(AgentInvalidAnswerError("opportunity", "bad", []), {"ids": []})
    }
    result = run(Plan(steps=(step("opportunities", "opportunity"),)), runners)
    assert result.status == "succeeded"
    assert result.steps[0].attempts == 2


def test_waits_are_capped() -> None:
    waits = Waits()
    policy = RetryPolicy(max_attempts=5, first_wait=3.0, factor=2.0, max_wait=8.0)
    runners = {"opportunity": FakeAgent(*[unavailable()] * 4, {"ids": []})}
    run(Plan(steps=(step("opportunities", "opportunity"),)), runners, waits, retry=policy)
    assert waits.seconds == [3.0, 6.0, 8.0, 8.0]


# --- a required step failing -----------------------------------------------------------


def test_required_step_failing_after_all_retries_stops_the_run() -> None:
    waits = Waits()
    runners = {
        "opportunity": FakeAgent({"ids": ["o1"]}),
        "matching": FakeAgent(unavailable(), unavailable(), unavailable()),
        "evidence": FakeAgent(),
        "development": FakeAgent(),
    }
    result = run(INTERNSHIPS, runners, waits)

    assert result.status == "failed"
    assert result.failed_step == "matches"
    assert waits.seconds == [1.0, 2.0]  # 3 attempts, 2 waits, no wait after the last
    by_id = {s.step_id: s for s in result.steps}
    assert by_id["matches"].status == "failed"
    assert by_id["matches"].attempts == 3
    assert by_id["matches"].error is not None
    assert by_id["matches"].error.code == "llm_unavailable"
    assert by_id["matches"].messages[-1].status == "failed"
    # Later steps never run.
    assert by_id["questionable"].status == "not_run"
    assert by_id["advice"].status == "not_run"
    assert runners["evidence"].received == []
    assert runners["development"].received == []
    # What did succeed is still there.
    assert result.results == {"opportunities": {"ids": ["o1"]}}


def test_a_not_retryable_error_fails_at_once() -> None:
    waits = Waits()
    runners = {"opportunity": FakeAgent(AgentToolError("opportunity", "get_opportunity", []))}
    result = run(Plan(steps=(step("opportunities", "opportunity"),)), runners, waits)

    assert result.status == "failed"
    assert result.steps[0].attempts == 1
    assert waits.seconds == []
    assert result.steps[0].error is not None
    assert result.steps[0].error.code == "agent_tool_failed"
    assert result.steps[0].error.retryable is False


def test_an_unexpected_exception_becomes_a_failed_step_not_a_crash() -> None:
    runners = {"opportunity": FakeAgent(KeyError("oops"))}
    result = run(Plan(steps=(step("opportunities", "opportunity"),)), runners)

    assert result.status == "failed"
    assert result.steps[0].error is not None
    assert result.steps[0].error.code == "step_crashed"
    assert "KeyError" in (result.steps[0].error.detail or "")


# --- an optional step failing ----------------------------------------------------------


def test_optional_step_failing_gives_a_partial_result() -> None:
    runners = {
        "opportunity": FakeAgent({"ids": ["o1"]}),
        "matching": FakeAgent({"best": "o1"}),
        "evidence": FakeAgent(unavailable(), unavailable(), unavailable()),
        "development": FakeAgent({"advice": []}),
    }
    result = run(INTERNSHIPS, runners)

    assert result.status == "partial"
    assert result.failed_step is None
    assert result.failed_optional == ["questionable"]
    assert "questionable" not in result.results
    # Steps after it still run.
    assert result.results["advice"] == {"advice": []}


def test_a_step_that_needs_a_failed_optional_step_is_skipped() -> None:
    plan = Plan(
        steps=(
            step("matches", "matching"),
            step("questionable", "evidence", needs=["matches"], optional=True),
            step("advice", "development", needs=["questionable"], optional=True),
        )
    )
    runners = {
        "matching": FakeAgent({"best": "o1"}),
        "evidence": FakeAgent(AgentToolError("evidence", "get_evidence", [])),
        "development": FakeAgent(),
    }
    result = run(plan, runners)

    assert result.status == "partial"
    by_id = {s.step_id: s for s in result.steps}
    assert by_id["advice"].status == "skipped"
    assert by_id["advice"].skipped_because == ["questionable"]
    assert runners["development"].received == []
    assert result.failed_optional == ["questionable", "advice"]


def test_a_required_step_that_needs_a_failed_optional_step_fails_the_run() -> None:
    plan = Plan(
        steps=(
            step("questionable", "evidence", optional=True),
            step("advice", "development", needs=["questionable"]),
        )
    )
    runners = {
        "evidence": FakeAgent(AgentToolError("evidence", "get_evidence", [])),
        "development": FakeAgent(),
    }
    result = run(plan, runners)
    assert result.status == "failed"
    assert result.failed_step == "advice"
    assert result.steps[1].status == "skipped"


# --- the plan itself -------------------------------------------------------------------


def test_a_step_may_only_need_earlier_steps() -> None:
    with pytest.raises(ValidationError, match="earlier"):
        Plan(steps=(step("a", "matching", needs=["b"]), step("b", "opportunity")))


def test_step_ids_are_unique() -> None:
    with pytest.raises(ValidationError, match="unique"):
        Plan(steps=(step("a", "matching"), step("a", "opportunity")))


def test_a_plan_has_at_least_one_step_and_never_sends_to_the_orchestrator() -> None:
    with pytest.raises(ValidationError):
        Plan(steps=())
    with pytest.raises(ValidationError, match="orchestrator"):
        Plan(steps=(step("a", "orchestrator"),))


def test_every_agent_in_the_plan_needs_a_runner() -> None:
    with pytest.raises(ValueError, match="development"):
        run(INTERNSHIPS, {"opportunity": FakeAgent(), "matching": FakeAgent()})


def test_retry_policy_needs_at_least_one_attempt() -> None:
    with pytest.raises(ValidationError):
        RetryPolicy(max_attempts=0)


# --- plugging in a real agent ----------------------------------------------------------


class Best(BaseModel):
    best: str


def test_agent_runner_runs_the_agent_loop_with_the_message() -> None:
    provider = ScriptedProvider(['{"action": "final_answer", "answer": {"best": "o1"}}'])
    definition = AgentDefinition(name="matching", instructions="Pick one.", answer_model=Best)
    runners = {"matching": agent_runner(definition, LLMClient(provider))}

    result = run_plan(
        Plan(steps=(step("matches", "matching"),)),
        context={"ids": ["o1"]},
        language="ar",
        runners=runners,
        sleep=Waits(),
    )

    assert result.status == "succeeded"
    assert result.results["matches"] == {"best": "o1"}
    prompt = provider.requests[0]
    assert "Task: do_matches" in prompt[1].content
    assert "Arabic" in prompt[0].content
