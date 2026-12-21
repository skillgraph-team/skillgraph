"""Tests for building the LLM client from settings (M2.2, D-034)."""

from pathlib import Path

import pytest
from pydantic import SecretStr

from app.config import Settings
from app.llm.cassettes import CassetteProvider
from app.llm.errors import ProviderConfigError
from app.llm.factory import build_provider
from app.llm.fallback import FallbackProvider
from app.llm.providers.gemini import GeminiProvider
from app.llm.providers.ollama import OllamaProvider


def settings(tmp_path: Path, **values: object) -> Settings:
    base: dict[str, object] = {"llm_cassette_dir": tmp_path, "llm_mode": "live"}
    base.update(values)
    # _env_file=None: the developer's own .env must not change what these tests see.
    return Settings(_env_file=None, **base)  # type: ignore[arg-type]


def chain(provider: FallbackProvider) -> list[str]:
    return [p.name for p in provider.providers]


def test_default_order_is_gemini_then_ollama(tmp_path: Path) -> None:
    provider = build_provider(settings(tmp_path, gemini_api_key=SecretStr("k")))

    assert chain(provider) == ["gemini", "ollama"]
    assert isinstance(provider.providers[0], GeminiProvider)
    assert isinstance(provider.providers[1], OllamaProvider)
    assert provider.providers[0].model == "gemini-3.5-flash-lite"
    assert provider.providers[1].model == "qwen2.5:7b"


def test_order_and_models_come_from_config(tmp_path: Path) -> None:
    provider = build_provider(settings(tmp_path, llm_providers="ollama", ollama_model="gemma3:4b"))

    assert chain(provider) == ["ollama"]
    assert provider.providers[0].model == "gemma3:4b"


def test_gemini_without_a_key_is_skipped_in_the_fallback_list(tmp_path: Path) -> None:
    provider = build_provider(settings(tmp_path, gemini_api_key=None))

    assert chain(provider) == ["ollama"]


def test_only_one_provider_means_no_fallback(tmp_path: Path) -> None:
    """Eval runs name one provider so results stay comparable (D-034)."""
    provider = build_provider(settings(tmp_path, gemini_api_key=SecretStr("k")), only="ollama")

    assert chain(provider) == ["ollama"]


def test_only_gemini_without_a_key_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ProviderConfigError, match="GEMINI_API_KEY"):
        build_provider(settings(tmp_path, gemini_api_key=None), only="gemini")


def test_unknown_provider_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ProviderConfigError, match="groq"):
        build_provider(settings(tmp_path, llm_providers="groq,ollama"))


def test_no_usable_provider_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ProviderConfigError):
        build_provider(settings(tmp_path, llm_providers="gemini", gemini_api_key=None))


@pytest.mark.parametrize("mode", ["record", "replay"])
def test_record_and_replay_wrap_each_provider_in_a_cassette(tmp_path: Path, mode: str) -> None:
    provider = build_provider(settings(tmp_path, llm_mode=mode, gemini_api_key=SecretStr("k")))

    assert all(isinstance(p, CassetteProvider) for p in provider.providers)
    assert chain(provider) == ["gemini", "ollama"]


def test_replay_works_without_a_gemini_key(tmp_path: Path) -> None:
    """Tests and CI replay Gemini cassettes without any key."""
    provider = build_provider(settings(tmp_path, llm_mode="replay", gemini_api_key=None))

    assert chain(provider) == ["gemini", "ollama"]
