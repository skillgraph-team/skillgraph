"""A local model through Ollama (D-034: the fallback provider), using Ollama's own
`/api/chat`. Not its OpenAI-compatible endpoint: only the own API can raise the context
window (`num_ctx`), and Ollama's default (~4k tokens) silently cuts off long CVs (T-171).
The window is 8k, or wider for a request that needs it (`context_window`, T-298).

Ollama-only settings stay in this file (D-005: nothing else is tuned to one model).
"""

import time
from collections.abc import Callable, Sequence

import httpx

from app.llm.errors import ProviderConfigError
from app.llm.providers.http import as_dict, post_json
from app.llm.types import ChatMessage, Reply

CONTEXT_TOKENS = 8192
"""The usual window: prompt + answer of every System C agent fit, on a 6 GB GPU."""
WIDER_WINDOWS = (16384, 32768)
"""For longer requests: the smallest that fits. 32k is
qwen2.5's own limit; a request beyond it is sent with 32k and Ollama cuts the start."""
CHARS_PER_TOKEN = 3
"""A cautious estimate (JSON, French and Arabic take more tokens per character than
English prose), so a request is never sent with a window that is too small."""
ANSWER_RESERVE = 2048
"""Room kept for the answer: more than any agent's answer uses (the longest are ~1,500
tokens), so the agents' requests keep the 8k window they always had."""


def context_window(messages: Sequence[ChatMessage], max_output_tokens: int) -> int:
    """The smallest window that holds the prompt and room for the answer."""
    reserve = min(max_output_tokens, ANSWER_RESERVE)
    needed = sum(len(m.content) for m in messages) // CHARS_PER_TOKEN + reserve
    for window in (CONTEXT_TOKENS, *WIDER_WINDOWS):
        if needed <= window:
            return window
    return WIDER_WINDOWS[-1]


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
                "num_ctx": context_window(messages, self._max_output_tokens),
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
        data = as_dict(data)
        content = as_dict(data.get("message")).get("content")
        return Reply(
            provider=self.name,
            model=self.model,
            text=content if isinstance(content, str) else "",
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
        )
