"""Google's Gemini API (D-034: the first provider), through its OpenAI-compatible
endpoint. The same request shape works for other OpenAI-compatible APIs (Groq, paid
providers), so adding one later is mostly a new URL and key.

JSON mode (`response_format: json_object`) makes Gemini answer with JSON; the expected
shape itself is in the prompt (the client adds it), because that works on every provider.
"""

import time
from collections.abc import Callable, Sequence

import httpx

from app.llm.providers.http import as_dict, post_json
from app.llm.types import ChatMessage, Reply

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        http: httpx.Client,
        *,
        model: str,
        api_key: str,
        timeout_seconds: float,
        retries: int,
        max_output_tokens: int,
        url: str = GEMINI_URL,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.model = model
        self._http = http
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._retries = retries
        self._max_output_tokens = max_output_tokens
        self._url = url
        self._sleep = sleep

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        payload = {
            "model": self.model,
            "messages": [m.model_dump() for m in messages],
            "temperature": 0,
            "max_tokens": self._max_output_tokens,
            "response_format": {"type": "json_object"},
        }
        data = post_json(
            self._http,
            self._url,
            payload,
            provider=self.name,
            headers={"Authorization": f"Bearer {self._api_key}"},
            timeout_seconds=self._timeout,
            retries=self._retries,
            sleep=self._sleep,
        )
        data = as_dict(data)
        choices = data.get("choices")
        first = as_dict(choices[0] if isinstance(choices, list) and choices else None)
        usage = as_dict(data.get("usage"))
        content = as_dict(first.get("message")).get("content")
        return Reply(
            provider=self.name,
            model=self.model,
            # No content (e.g. a blocked answer) is an empty answer: the client repairs it.
            text=content if isinstance(content, str) else "",
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
        )
