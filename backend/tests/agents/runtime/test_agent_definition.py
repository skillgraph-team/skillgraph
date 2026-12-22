"""Tests for agent definitions and the step shape built from them (M5.1)."""

import pytest
from pydantic import BaseModel, ValidationError

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.steps import FinalAnswer, step_model


class Answer(BaseModel):
    ok: bool


class Query(BaseModel):
    id: int


class Found(BaseModel):
    name: str


def definition(**limits: int) -> AgentDefinition[Answer]:
    return AgentDefinition(name="profile", instructions="i", answer_model=Answer, **limits)


def test_limits_have_safe_defaults() -> None:
    d = definition()

    assert 1 <= d.max_steps <= 10
    assert d.max_tokens > 0


@pytest.mark.parametrize("limits", [{"max_steps": 0}, {"max_tokens": 0}])
def test_limits_must_be_positive(limits: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        definition(**limits)


def test_step_shape_is_the_agents_own_final_answer() -> None:
    model = step_model(definition())

    done = model.model_validate_json('{"action": "final_answer", "answer": {"ok": true}}').root

    assert isinstance(done, FinalAnswer) and done.answer == Answer(ok=True)
    with pytest.raises(ValidationError):
        model.model_validate_json('{"action": "final_answer", "answer": {"ok": "maybe"}}')


def test_only_a_final_answer_fits() -> None:
    model = step_model(definition())

    with pytest.raises(ValidationError):
        model.model_validate_json('{"action": "call_tool", "tool": "x", "arguments": {}}')
    assert "call_tool" not in model.model_json_schema().__repr__()
