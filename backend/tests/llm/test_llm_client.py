"""Tests for the LLM client (M2.2): checked answers, the one repair attempt, and the
per-call record of tokens and time."""

import json

import pytest
from pydantic import BaseModel

from app.llm.client import LLMClient
from app.llm.errors import InvalidOutputError, ProviderUnavailableError
from app.llm.types import ChatMessage
from tests.llm.fakes import ScriptedProvider


class Skills(BaseModel):
    skills: list[str]


GOOD = '{"skills": ["python", "sql"]}'
ASK = [
    ChatMessage(role="system", content="You list skills."),
    ChatMessage(role="user", content="CV: Python, SQL"),
]


class Clock:
    """Each reading is 1.5 s after the previous one."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 1.5
        return self.now


def test_valid_answer_comes_back_as_a_checked_object() -> None:
    provider = ScriptedProvider([GOOD])

    result = LLMClient(provider).complete(ASK, Skills)

    assert result.value == Skills(skills=["python", "sql"])
    assert len(provider.requests) == 1


def test_every_call_records_provider_model_tokens_and_time() -> None:
    provider = ScriptedProvider([GOOD], name="gemini", model="gemini-x")

    result = LLMClient(provider, clock=Clock()).complete(ASK, Skills)

    (call,) = result.calls
    assert (call.provider, call.model) == ("gemini", "gemini-x")
    assert (call.prompt_tokens, call.completion_tokens) == (10, 5)
    assert call.seconds == pytest.approx(1.5)
    assert call.purpose == "answer"
    assert call.source == "live"
    assert result.total_tokens == 15


def test_schema_is_added_to_the_system_message() -> None:
    provider = ScriptedProvider([GOOD])

    LLMClient(provider).complete(ASK, Skills)

    sent = provider.requests[0]
    assert [m.role for m in sent] == ["system", "user"]
    assert sent[0].content.startswith("You list skills.")
    assert json.dumps(Skills.model_json_schema()) in sent[0].content
    assert sent[1] == ASK[1]


def test_schema_gets_its_own_system_message_when_there_is_none() -> None:
    provider = ScriptedProvider([GOOD])

    LLMClient(provider).complete([ChatMessage(role="user", content="hi")], Skills)

    assert [m.role for m in provider.requests[0]] == ["system", "user"]


@pytest.mark.parametrize(
    "bad",
    [
        "Sure! Here are the skills: python, sql",  # not JSON at all
        '{"skills": ["python"',  # cut off
        '{"skill_list": ["python"]}',  # JSON, wrong shape
    ],
)
def test_invalid_answer_gets_one_repair_attempt(bad: str) -> None:
    provider = ScriptedProvider([bad, GOOD])

    result = LLMClient(provider).complete(ASK, Skills)

    assert result.value.skills == ["python", "sql"]
    assert [c.purpose for c in result.calls] == ["answer", "repair"]
    repair = provider.requests[1]
    # The repair request repeats the conversation, shows the bad answer, and says what's wrong.
    assert repair[: len(provider.requests[0])] == provider.requests[0]
    assert repair[-2] == ChatMessage(role="assistant", content=bad)
    assert repair[-1].role == "user"
    assert "not valid" in repair[-1].content


def test_invalid_twice_raises_a_clear_error_after_exactly_one_repair() -> None:
    provider = ScriptedProvider(["not json", "still not json"])

    with pytest.raises(InvalidOutputError) as caught:
        LLMClient(provider).complete(ASK, Skills)

    assert len(provider.requests) == 2
    err = caught.value
    assert err.code == "llm_invalid_output"
    assert "Skills" in str(err) and "repair" in str(err)
    assert err.raw == "still not json"
    assert err.errors  # what was wrong, for the logs


def test_unavailable_provider_is_not_treated_as_a_bad_answer() -> None:
    provider = ScriptedProvider([ProviderUnavailableError("fake", "rate_limited")])

    with pytest.raises(ProviderUnavailableError):
        LLMClient(provider).complete(ASK, Skills)

    assert len(provider.requests) == 1
