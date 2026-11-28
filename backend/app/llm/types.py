"""The data that goes in and out of an LLM call: messages, a provider's raw reply, the
record kept for each call, and the checked result the client returns.

`Provider` is the interface every provider implements (Gemini, Ollama, the fallback
list, the cassette wrapper, and test fakes): send messages, get back raw text plus token
counts. Checking the text against the expected shape is the client's job, not theirs.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict


class ChatMessage(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str


class Reply(BaseModel):
    """What a provider sent back, before any checking. Token counts are None when the
    provider doesn't report them."""

    model_config = ConfigDict(frozen=True)

    provider: str
    model: str
    text: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    source: Literal["live", "cassette"] = "live"


class Provider(Protocol):
    name: str
    model: str

    def complete(self, messages: Sequence[ChatMessage]) -> Reply: ...


class CallRecord(BaseModel):
    """One request to the LLM: who answered, tokens, and how long it took."""

    provider: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    seconds: float
    source: Literal["live", "cassette"]
    purpose: Literal["answer", "repair"]


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    """The checked answer, plus a record of every call it took (1, or 2 with a repair)."""

    value: T
    calls: list[CallRecord]

    @property
    def total_tokens(self) -> int:
        return sum((c.prompt_tokens or 0) + (c.completion_tokens or 0) for c in self.calls)
