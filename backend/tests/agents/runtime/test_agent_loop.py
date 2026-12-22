"""Tests for the agent loop (M5.1). The LLM is a fake that follows a script, behind the
real `LLMClient`, so the answer checking and the one repair attempt are the real ones."""

import json

import pytest
from pydantic import BaseModel

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.errors import (
    AgentInvalidAnswerError,
    AgentStepLimitError,
    AgentTokenLimitError,
)
from app.agents.runtime.loop import run_agent
from app.agents.runtime.refs import SkillRef
from app.llm.client import LLMClient
from app.llm.errors import ProviderUnavailableError
from tests.llm.fakes import ScriptedProvider


class Verdict(BaseModel):
    skill: SkillRef
    status: str


def agent(max_steps: int = 4, max_tokens: int = 10_000) -> AgentDefinition[Verdict]:
    return AgentDefinition(
        name="evidence",
        instructions="Judge the evidence for the skill.",
        answer_model=Verdict,
        max_steps=max_steps,
        max_tokens=max_tokens,
    )


def final(skill: str = "python", status: str = "demonstrated") -> str:
    return json.dumps({"action": "final_answer", "answer": {"skill": skill, "status": status}})


INVENTED = final(skill="cobol")
"""An answer citing a skill the agent wasn't given: sent back, so it takes a step."""


def run(definition: AgentDefinition[Verdict], provider: ScriptedProvider, language: str = "en"):  # type: ignore[no-untyped-def]
    return run_agent(
        definition,
        task="judge_evidence",
        context={"skill": "python"},
        language=language,  # type: ignore[arg-type]
        llm=LLMClient(provider),
        known_refs={"skill": ["python"]},
    )


# --- direct answer -------------------------------------------------------------------


def test_direct_answer_in_one_step() -> None:
    provider = ScriptedProvider([final()])

    result = run(agent(), provider)

    assert result.answer == Verdict(skill="python", status="demonstrated")
    assert [s.rejected_refs for s in result.steps] == [[]]
    assert len(provider.requests) == 1


def test_first_request_has_instructions_task_context_and_language() -> None:
    provider = ScriptedProvider([final()])

    run(agent(), provider, language="fr")

    system, user = provider.requests[0]
    assert system.role == "system" and user.role == "user"
    assert system.content.startswith("Judge the evidence for the skill.")
    assert "French" in system.content
    assert "judge_evidence" in user.content
    assert '"skill": "python"' in user.content


# --- an answer that's sent back ------------------------------------------------------


def test_a_rejected_answer_goes_back_to_the_llm_with_the_reason() -> None:
    provider = ScriptedProvider([INVENTED, final()])

    result = run(agent(), provider)

    assert result.answer.skill == "python"
    assert [s.rejected_refs for s in result.steps] == [["skill:cobol"], []]
    second = provider.requests[1]
    assert second[-2].role == "assistant" and '"cobol"' in second[-2].content
    assert second[-1].role == "user" and "skill:cobol" in second[-1].content


def test_an_agent_cannot_ask_for_anything_but_a_final_answer() -> None:
    call = '{"action": "call_tool", "tool": "delete_profile", "arguments": {}}'
    provider = ScriptedProvider([call, call])

    with pytest.raises(AgentInvalidAnswerError):
        run(agent(), provider)


# --- limits --------------------------------------------------------------------------


def test_step_limit_stops_an_agent_that_never_answers() -> None:
    provider = ScriptedProvider([INVENTED] * 3)

    with pytest.raises(AgentStepLimitError) as caught:
        run(agent(max_steps=3), provider)

    assert len(provider.requests) == 3
    assert caught.value.code == "agent_step_limit"
    assert caught.value.agent == "evidence"
    assert len(caught.value.steps) == 3


def test_final_answer_on_the_last_allowed_step_is_accepted() -> None:
    provider = ScriptedProvider([INVENTED, final()])

    result = run(agent(max_steps=2), provider)

    assert result.answer.skill == "python"


def test_token_limit_stops_the_run_before_the_next_step() -> None:
    # Each fake call uses 15 tokens.
    provider = ScriptedProvider([INVENTED, INVENTED, final()])

    with pytest.raises(AgentTokenLimitError) as caught:
        run(agent(max_tokens=20), provider)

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
    provider = ScriptedProvider([INVENTED, final()])

    result = run(agent(), provider)

    assert len(result.calls) == 2
    assert result.total_tokens == 30
    assert [s.number for s in result.steps] == [1, 2]
