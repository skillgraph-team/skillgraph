"""Builds the LLM client from settings (`LLM_*`, `GEMINI_*`, `OLLAMA_*` in `.env`).

    client = build_client()                  # the app: Gemini, then Ollama (D-034)
    client = build_client(only="ollama")     # the eval: one provider, never falls back

Each provider in `LLM_PROVIDERS` is built, wrapped in a cassette when `LLM_MODE` is
`record` or `replay`, and put in a `FallbackProvider` in that order. Gemini without a key
is left out of the list (with a warning) unless it was asked for with `only`; replay
needs no key at all, so tests and CI run without one.

Every provider shares one `httpx.Client` (`shared_http()`, thread-safe, made once per
process): building a provider per request used to leave a connection pool open each time.
"""

import logging
import threading

import httpx

from app.config import Settings, get_settings
from app.llm.cassettes import CassetteProvider
from app.llm.client import LLMClient
from app.llm.errors import ProviderConfigError
from app.llm.fallback import FallbackProvider
from app.llm.providers.gemini import GeminiProvider
from app.llm.providers.ollama import OllamaProvider
from app.llm.types import Provider

logger = logging.getLogger(__name__)

KNOWN_PROVIDERS = ("gemini", "ollama")

_http: httpx.Client | None = None
_http_lock = threading.Lock()


def shared_http() -> httpx.Client:
    """The one HTTP client every LLM provider uses (connection pool reused, never leaked)."""
    global _http
    with _http_lock:
        if _http is None:
            _http = httpx.Client()
        return _http


def build_client(settings: Settings | None = None, *, only: str | None = None) -> LLMClient:
    return LLMClient(build_provider(settings or get_settings(), only=only))


def build_provider(settings: Settings, *, only: str | None = None) -> FallbackProvider:
    names = [only] if only else [n.strip() for n in settings.llm_providers.split(",") if n.strip()]
    http = shared_http()
    providers: list[Provider] = []
    for name in names:
        provider = _build_one(name, settings, http, required=only is not None)
        if provider is None:
            continue
        if settings.llm_mode != "live":
            provider = CassetteProvider(
                provider, mode=settings.llm_mode, cassette_dir=settings.llm_cassette_dir
            )
        providers.append(provider)
    if not providers:
        raise ProviderConfigError(
            f"no usable LLM provider in LLM_PROVIDERS={settings.llm_providers!r}"
        )
    return FallbackProvider(providers)


def _build_one(
    name: str, settings: Settings, http: httpx.Client, *, required: bool
) -> Provider | None:
    if name == "gemini":
        key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
        if not key and settings.llm_mode != "replay":
            if required:
                raise ProviderConfigError("Gemini was asked for but GEMINI_API_KEY is empty")
            logger.warning("GEMINI_API_KEY is empty: Gemini is left out of the provider list")
            return None
        return GeminiProvider(
            http,
            model=settings.gemini_model,
            api_key=key,
            url=settings.gemini_url,
            timeout_seconds=settings.gemini_timeout_seconds,
            retries=settings.gemini_retries,
            max_output_tokens=settings.llm_max_output_tokens,
        )
    if name == "ollama":
        return OllamaProvider(
            http,
            model=settings.ollama_model,
            url=settings.ollama_url,
            timeout_seconds=settings.ollama_timeout_seconds,
            retries=settings.ollama_retries,
            max_output_tokens=settings.llm_max_output_tokens,
        )
    raise ProviderConfigError(f"unknown LLM provider {name!r}; known: {', '.join(KNOWN_PROVIDERS)}")
