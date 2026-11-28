"""Tests for agent definitions and the step shape built from them (M5.1)."""

import pytest
from pydantic import BaseModel, ValidationError

from app.agents.runtime.definition import AgentDefinition, Tool
from app.agents.runtime.steps import CallTool, FinalAnswer, step_model


class Answer(BaseModel):
    ok: bool


class Query(BaseModel):
    id: int


class Found(BaseModel):
    name: str


def tool(name: str) -> Tool[Query, Found]:
    return Tool(name=name, description="d", input_model=Query, run=lambda q: Found(name="x"))


def definition(*tools: Tool, **limits: int) -> AgentDefinition[Answer]:
    return AgentDefinition(
        name="profile", instructions="i", answer_model=Answer, tools=tools, **limits
    )


def test_limits_have_safe_defaults() -> None:
    d = definition()

    assert 1 <= d.max_steps <= 10
    assert d.max_tokens > 0


@pytest.mark.parametrize("limits", [{"max_steps": 0}, {"max_tokens": 0}])
def test_limits_must_be_positive(limits: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        definition(**limits)


def test_tool_names_must_be_unique() -> None:
    with pytest.raises(ValueError, match="get_x"):
        definition(tool("get_x"), tool("get_x"))


@pytest.mark.parametrize("name", ["Get-Profile", "get profile", ""])
def test_tool_names_are_snake_case_codes(name: str) -> None:
    with pytest.raises(ValueError):
        tool(name)


def test_step_shape_accepts_a_given_tool_or_a_final_answer() -> None:
    model = step_model(definition(tool("get_profile")))

    call = model.model_validate_json(
        '{"action": "call_tool", "tool": "get_profile", "arguments": {"id": 1}}'
    ).root
    done = model.model_validate_json('{"action": "final_answer", "answer": {"ok": true}}').root

    assert isinstance(call, CallTool) and call.tool == "get_profile"
    assert isinstance(done, FinalAnswer) and done.answer == Answer(ok=True)


def test_step_shape_leaves_tool_names_to_the_loop_but_rejects_wrong_answers() -> None:
    """M5.2 (T-188): any tool name fits the shape, so the loop can refuse it clearly."""
    model = step_model(definition(tool("get_profile")))

    call = model.model_validate_json('{"action": "call_tool", "tool": "save", "arguments": {}}')
    assert call.root.tool == "save"
    with pytest.raises(ValidationError):
        model.model_validate_json('{"action": "final_answer", "answer": {"ok": "maybe"}}')


def test_without_tools_only_a_final_answer_fits() -> None:
    model = step_model(definition())

    with pytest.raises(ValidationError):
        model.model_validate_json('{"action": "call_tool", "tool": "x", "arguments": {}}')
    assert "call_tool" not in model.model_json_schema().__repr__()
