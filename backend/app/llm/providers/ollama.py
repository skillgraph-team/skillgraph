"""A local model through Ollama (D-034: the fallback provider), using Ollama's own
`/api/chat`. Not its OpenAI-compatible endpoint: only the own API can raise the context
window (`num_ctx`), and Ollama's default (~4k tokens) silently cuts off long CVs (T-171).

Ollama-only settings stay in this file (D-005: nothing else is tuned to one model).
"""

import time
from collections.abc import Callable, Sequence

import httpx

from app.llm.errors import ProviderConfigError
from app.llm.providers.http import post_json
from app.llm.types import ChatMessage, Reply

CONTEXT_TOKENS = 8192
"""Prompt + answer must fit. 8k fits the M2.1 spike's prompts on a 6 GB GPU."""


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        http: httpx.Client,
        *,
        model: str,
        url: str,
        timeout_seconds: float,
        retries: int,
        max_output_tokens: int,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.model = model
        self._http = http
        self._url = url.rstrip("/") + "/api/chat"
        self._timeout = timeout_seconds
        self._retries = retries
        self._max_output_tokens = max_output_tokens
        self._sleep = sleep

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        payload = {
            "model": self.model,
            "messages": [m.model_dump() for m in messages],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0,
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": self._max_output_tokens,
            },
        }
        try:
            data = post_json(
                self._http,
                self._url,
                payload,
                provider=self.name,
                headers={},
                timeout_seconds=self._timeout,
                retries=self._retries,
                sleep=self._sleep,
            )
        except ProviderConfigError as err:
            if err.status == 404:
                raise ProviderConfigError(
                    f"{err}. Is the model downloaded? Run: ollama pull {self.model}", status=404
                ) from err
            raise
        return Reply(
            provider=self.name,
            model=self.model,
            text=(data.get("message") or {}).get("content") or "",
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
        )
