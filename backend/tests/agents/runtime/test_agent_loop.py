"""Tests for the agent loop (M5.1). The LLM is a fake that follows a script, behind the
real `LLMClient`, so the answer checking and the one repair attempt are the real ones."""

import json

import pytest
from pydantic import BaseModel

from app.agents.runtime.definition import AgentDefinition, Tool
from app.agents.runtime.errors import (
    AgentInvalidAnswerError,
    AgentStepLimitError,
    AgentTokenLimitError,
    AgentToolError,
)
from app.agents.runtime.loop import run_agent
from app.llm.client import LLMClient
from app.llm.errors import ProviderUnavailableError
from tests.llm.fakes import ScriptedProvider


class Verdict(BaseModel):
    skill: str
    status: str


class EvidenceQuery(BaseModel):
    skill: str


class EvidenceList(BaseModel):
    quotes: list[str]


class ToolSpy:
    """A read-only tool that remembers what it was asked."""

    def __init__(self) -> None:
        self.asked: list[EvidenceQuery] = []

    def __call__(self, query: EvidenceQuery) -> EvidenceList:
        self.asked.append(query)
        return EvidenceList(quotes=[f"Built a REST API in {query.skill}"])


def get_evidence(spy: ToolSpy) -> Tool[EvidenceQuery, EvidenceList]:
    return Tool(
        name="get_evidence",
        description="The evidence quotes for one skill.",
        input_model=EvidenceQuery,
        run=spy,
    )


def agent(*tools: Tool, max_steps: int = 4, max_tokens: int = 10_000) -> AgentDefinition[Verdict]:
    return AgentDefinition(
        name="evidence",
        instructions="Judge the evidence for the skill.",
        answer_model=Verdict,
        tools=tools,
        max_steps=max_steps,
        max_tokens=max_tokens,
    )


def final(skill: str = "python", status: str = "demonstrated") -> str:
    return json.dumps({"action": "final_answer", "answer": {"skill": skill, "status": status}})


def call(tool: str = "get_evidence", **arguments: object) -> str:
    return json.dumps({"action": "call_tool", "tool": tool, "arguments": arguments})


def run(definition: AgentDefinition[Verdict], provider: ScriptedProvider, language: str = "en"):  # type: ignore[no-untyped-def]
    return run_agent(
        definition,
        task="judge_evidence",
        context={"skill": "python"},
        language=language,  # type: ignore[arg-type]
        llm=LLMClient(provider),
    )


# --- direct answer -------------------------------------------------------------------


def test_direct_answer_in_one_step() -> None:
    provider = ScriptedProvider([final()])

    result = run(agent(), provider)

    assert result.answer == Verdict(skill="python", status="demonstrated")
    assert [s.action for s in result.steps] == ["final_answer"]
    assert len(provider.requests) == 1


def test_first_request_has_instructions_task_context_and_language() -> None:
    provider = ScriptedProvider([final()])

    run(agent(get_evidence(ToolSpy())), provider, language="fr")

    system, user = provider.requests[0]
    assert system.role == "system" and user.role == "user"
    assert system.content.startswith("Judge the evidence for the skill.")
    assert "get_evidence" in system.content and "The evidence quotes" in system.content
    assert json.dumps(EvidenceQuery.model_json_schema()) in system.content
    assert "French" in system.content
    assert "judge_evidence" in user.content
    assert '"skill": "python"' in user.content


# --- tool use ------------------------------------------------------------------------


def test_tool_call_is_run_and_its_result_goes_back_to_the_llm() -> None:
    spy = ToolSpy()
    provider = ScriptedProvider([call(skill="python"), final()])

    result = run(agent(get_evidence(spy)), provider)

    assert spy.asked == [EvidenceQuery(skill="python")]
    assert result.answer.status == "demonstrated"
    assert [(s.action, s.tool) for s in result.steps] == [
        ("call_tool", "get_evidence"),
        ("final_answer", None),
    ]
    second = provider.requests[1]
    assert second[-2].role == "assistant" and '"get_evidence"' in second[-2].content
    assert second[-1].role == "user"
    assert "Built a REST API in python" in second[-1].content


def test_tool_with_invalid_arguments_is_not_run_and_the_llm_is_told() -> None:
    spy = ToolSpy()
    provider = ScriptedProvider([call(language="python"), call(skill="python"), final()])

    result = run(agent(get_evidence(spy)), provider)

    assert spy.asked == [EvidenceQuery(skill="python")]
    assert [s.arguments_valid for s in result.steps] == [False, True, None]
    told = provider.requests[1][-1].content
    assert "not run" in told and "skill" in told


def test_a_tool_the_agent_was_not_given_is_refused_not_run() -> None:
    """M5.2 (T-188): a clear refusal, not a repair. More in test_tool_permissions.py."""
    spy = ToolSpy()
    provider = ScriptedProvider([call("delete_profile"), final()])

    result = run(agent(get_evidence(spy)), provider)

    assert spy.asked == []
    assert result.steps[0].refused is True
    assert [c.purpose for c in result.steps[0].calls] == ["answer"]


def test_an_agent_without_tools_cannot_call_one() -> None:
    provider = ScriptedProvider([call(skill="python"), call(skill="python")])

    with pytest.raises(AgentInvalidAnswerError):
        run(agent(), provider)


def test_a_failing_tool_stops_the_run_with_a_clear_error() -> None:
    def broken(query: EvidenceQuery) -> EvidenceList:
        raise LookupError("no such profile")

    tool = Tool(name="get_evidence", description="x", input_model=EvidenceQuery, run=broken)
    provider = ScriptedProvider([call(skill="python")])

    with pytest.raises(AgentToolError) as caught:
        run(agent(tool), provider)

    assert caught.value.code == "agent_tool_failed"
    assert caught.value.tool == "get_evidence"
    assert isinstance(caught.value.__cause__, LookupError)


# --- limits --------------------------------------------------------------------------


def test_step_limit_stops_an_agent_that_never_answers() -> None:
    spy = ToolSpy()
    provider = ScriptedProvider([call(skill="python")] * 3)

    with pytest.raises(AgentStepLimitError) as caught:
        run(agent(get_evidence(spy), max_steps=3), provider)

    assert len(provider.requests) == 3
    assert len(spy.asked) == 2  # the last step's tool call is pointless, so it isn't run
    assert caught.value.code == "agent_step_limit"
    assert caught.value.agent == "evidence"
    assert len(caught.value.steps) == 3


def test_final_answer_on_the_last_allowed_step_is_accepted() -> None:
    provider = ScriptedProvider([call(skill="python"), final()])

    result = run(agent(get_evidence(ToolSpy()), max_steps=2), provider)

    assert result.answer.skill == "python"


def test_token_limit_stops_the_run_before_the_next_step() -> None:
    # Each fake call uses 15 tokens.
    provider = ScriptedProvider([call(skill="python"), call(skill="python"), final()])

    with pytest.raises(AgentTokenLimitError) as caught:
        run(agent(get_evidence(ToolSpy()), max_tokens=20), provider)

    assert len(provider.requests) == 2
    assert caught.value.code == "agent_token_limit"


def test_final_answer_is_kept_even_if_it_crosses_the_token_limit() -> None:
    provider = ScriptedProvider([final()])

    result = run(agent(max_tokens=1), provider)

    assert result.answer.skill == "python"


# --- invalid answer ------------------------------------------------------------------


def test_invalid_final_answer_is_repaired_once() -> None:
    bad = json.dumps({"action": "final_answer", "answer": {"skill": "python"}})  # no status
    provider = ScriptedProvider([bad, final()])

    result = run(agent(), provider)

    assert result.answer.status == "demonstrated"
    assert [c.purpose for c in result.calls] == ["answer", "repair"]


def test_invalid_answer_twice_is_a_clear_error() -> None:
    provider = ScriptedProvider(["I think it's demonstrated.", '{"action": "final_answer"}'])

    with pytest.raises(AgentInvalidAnswerError) as caught:
        run(agent(), provider)

    err = caught.value
    assert err.code == "agent_invalid_answer"
    assert err.agent == "evidence"
    assert "step 1" in str(err)
    assert err.__cause__ is not None


def test_provider_outage_is_not_hidden() -> None:
    provider = ScriptedProvider([ProviderUnavailableError("fake", "timeout")])

    with pytest.raises(ProviderUnavailableError):
        run(agent(), provider)


# --- the record ----------------------------------------------------------------------


def test_result_counts_every_llm_call_and_token() -> None:
    provider = ScriptedProvider([call(skill="python"), final()])

    result = run(agent(get_evidence(ToolSpy())), provider)

    assert len(result.calls) == 2
    assert result.total_tokens == 30
    assert [s.number for s in result.steps] == [1, 2]
