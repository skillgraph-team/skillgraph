"""Tests for record/replay (M2.2): answers saved as cassette files named after the
request, and replayed without the network."""

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.llm.cassettes import CassetteProvider, cassette_path
from app.llm.client import LLMClient
from app.llm.errors import CassetteMissingError, ProviderUnavailableError
from app.llm.types import ChatMessage
from tests.llm.fakes import ScriptedProvider

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "llm" / "cassettes"
ASK = [ChatMessage(role="user", content="Liste trois compétences.")]


def test_record_mode_saves_a_new_cassette(tmp_path: Path) -> None:
    inner = ScriptedProvider(['{"a": 1}'], name="gemini", model="gemini-x")

    reply = CassetteProvider(inner, mode="record", cassette_dir=tmp_path).complete(ASK)

    path = cassette_path(tmp_path, "gemini", "gemini-x", ASK)
    assert path.exists()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["provider"] == "gemini" and saved["model"] == "gemini-x"
    assert saved["messages"] == [{"role": "user", "content": "Liste trois compétences."}]
    assert saved["reply"]["text"] == '{"a": 1}'
    assert reply.source == "live"


def test_record_mode_reuses_an_existing_cassette(tmp_path: Path) -> None:
    inner = ScriptedProvider(['{"a": 1}'])
    provider = CassetteProvider(inner, mode="record", cassette_dir=tmp_path)

    provider.complete(ASK)
    again = provider.complete(ASK)

    assert len(inner.requests) == 1
    assert again.source == "cassette"
    assert again.text == '{"a": 1}'


def test_replay_mode_never_calls_the_provider(tmp_path: Path) -> None:
    CassetteProvider(ScriptedProvider(['{"a": 1}']), mode="record", cassette_dir=tmp_path).complete(
        ASK
    )
    inner = ScriptedProvider([])

    reply = CassetteProvider(inner, mode="replay", cassette_dir=tmp_path).complete(ASK)

    assert inner.requests == []
    assert (reply.text, reply.prompt_tokens, reply.completion_tokens) == ('{"a": 1}', 10, 5)
    assert reply.source == "cassette"


def test_replay_without_a_cassette_is_a_clear_error(tmp_path: Path) -> None:
    provider = CassetteProvider(ScriptedProvider([]), mode="replay", cassette_dir=tmp_path)

    with pytest.raises(CassetteMissingError) as caught:
        provider.complete(ASK)

    assert caught.value.path == cassette_path(tmp_path, "fake", "m1", ASK)
    assert "record" in str(caught.value)


def test_cassette_name_depends_on_provider_model_and_messages(tmp_path: Path) -> None:
    base = cassette_path(tmp_path, "gemini", "gemini-x", ASK)
    other_ask = [ChatMessage(role="user", content="List three skills.")]

    assert cassette_path(tmp_path, "gemini", "gemini-x", ASK) == base
    assert cassette_path(tmp_path, "ollama", "gemini-x", ASK) != base
    assert cassette_path(tmp_path, "gemini", "gemini-y", ASK) != base
    assert cassette_path(tmp_path, "gemini", "gemini-x", other_ask) != base
    assert cassette_path(tmp_path, "ollama", "qwen2.5:7b", ASK).name.startswith(
        "ollama__qwen2.5-7b__"
    )


def test_unavailable_answer_is_recorded_and_replayed(tmp_path: Path) -> None:
    down = ProviderUnavailableError("gemini", "rate_limited")
    with pytest.raises(ProviderUnavailableError):
        CassetteProvider(
            ScriptedProvider([down], name="gemini"), mode="record", cassette_dir=tmp_path
        ).complete(ASK)

    with pytest.raises(ProviderUnavailableError) as caught:
        CassetteProvider(
            ScriptedProvider([], name="gemini"), mode="replay", cassette_dir=tmp_path
        ).complete(ASK)

    assert caught.value.reason == "rate_limited"


def test_record_mode_retries_a_provider_that_was_unavailable_last_time(tmp_path: Path) -> None:
    inner = ScriptedProvider(
        [ProviderUnavailableError("gemini", "rate_limited"), '{"a": 1}'], name="gemini"
    )
    provider = CassetteProvider(inner, mode="record", cassette_dir=tmp_path)

    with pytest.raises(ProviderUnavailableError):
        provider.complete(ASK)
    reply = provider.complete(ASK)

    assert reply.text == '{"a": 1}'
    assert len(inner.requests) == 2


class Skills(BaseModel):
    skills: list[str]


def test_committed_cassette_replays_through_the_client() -> None:
    """A cassette saved in the repo answers a full client call with the network off."""
    ask = [
        ChatMessage(role="system", content="You list skills."),
        ChatMessage(role="user", content="CV: Python, SQL"),
    ]
    provider = CassetteProvider(
        ScriptedProvider([], name="ollama", model="qwen2.5:7b"),
        mode="replay",
        cassette_dir=FIXTURES,
    )

    result = LLMClient(provider).complete(ask, Skills)

    assert result.value.skills == ["python", "sql"]
    assert result.calls[0].source == "cassette"
