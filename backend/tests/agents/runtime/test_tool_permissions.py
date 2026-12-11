"""Tests for tool permissions (M5.2): each agent gets only the tools it's allowed, and an
agent asking for any other tool gets a clear refusal instead of a run."""

import json

import pytest
from pydantic import BaseModel

from app.agents.runtime.definition import AgentDefinition, Tool
from app.agents.runtime.loop import run_agent
from app.agents.runtime.permissions import TOOL_PERMISSIONS, ToolNotAllowedError, tools_for
from app.llm.client import LLMClient
from tests.llm.fakes import ScriptedProvider


class Nothing(BaseModel):
    pass


class Done(BaseModel):
    ok: bool


def tool(name: str, calls: list[str] | None = None) -> Tool[Nothing, Done]:
    def run(_: Nothing) -> Done:
        if calls is not None:
            calls.append(name)
        return Done(ok=True)

    return Tool(name=name, description=f"{name} tool.", input_model=Nothing, run=run)


ALL = (tool("get_profile"), tool("get_evidence"), tool("get_opportunity"))


def test_every_agent_has_an_entry_and_the_orchestrator_has_no_tools() -> None:
    assert set(TOOL_PERMISSIONS) == {
        "orchestrator",
        "profile",
        "evidence",
        "opportunity",
        "matching",
        "development",
        "assessment",
        "training",
    }
    assert TOOL_PERMISSIONS["orchestrator"] == frozenset()
    assert TOOL_PERMISSIONS["assessment"] == frozenset()  # M11.9: everything is in its context
    assert TOOL_PERMISSIONS["training"] == frozenset()  # M15.4: aggregates only, no reading
    assert TOOL_PERMISSIONS["opportunity"] == frozenset({"get_opportunity"})
    assert TOOL_PERMISSIONS["matching"] == frozenset(
        {"get_profile", "get_evidence", "get_opportunity"}
    )


def test_tools_for_keeps_only_the_allowed_ones() -> None:
    assert [t.name for t in tools_for("opportunity", ALL)] == ["get_opportunity"]
    assert [t.name for t in tools_for("evidence", ALL)] == ["get_profile", "get_evidence"]
    assert tools_for("orchestrator", ALL) == ()


def test_defining_an_agent_with_a_tool_it_may_not_use_fails_at_once() -> None:
    with pytest.raises(ToolNotAllowedError, match="get_profile") as caught:
        AgentDefinition(
            name="opportunity", instructions="i", answer_model=Done, tools=(tool("get_profile"),)
        )

    assert caught.value.agent == "opportunity"


def test_a_tool_nobody_may_use_cannot_be_given_to_any_agent() -> None:
    with pytest.raises(ToolNotAllowedError):
        AgentDefinition(
            name="matching", instructions="i", answer_model=Done, tools=(tool("save_skill"),)
        )


def test_an_agent_calling_a_tool_it_was_not_given_gets_a_clear_error() -> None:
    """Done when (M5.2): the tool doesn't run and the LLM is told which tools it has."""
    calls: list[str] = []
    agent = AgentDefinition(
        name="evidence",
        instructions="i",
        answer_model=Done,
        tools=(tool("get_evidence", calls),),
    )
    provider = ScriptedProvider(
        [
            json.dumps({"action": "call_tool", "tool": "get_opportunity", "arguments": {}}),
            json.dumps({"action": "final_answer", "answer": {"ok": True}}),
        ]
    )

    result = run_agent(agent, task="t", context={}, language="en", llm=LLMClient(provider))

    assert calls == []
    assert result.steps[0].refused is True
    told = provider.requests[1][-1].content
    assert "get_opportunity" in told and "not available" in told
    assert "get_evidence" in told  # what it may use instead
    assert result.answer.ok is True
