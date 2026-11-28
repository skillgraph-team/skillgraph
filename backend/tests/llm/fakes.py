"""A fake LLM provider for tests: it gives back a script of answers or errors, in order,
and remembers every request it got."""

from collections.abc import Sequence

from app.llm.types import ChatMessage, Reply


class ScriptedProvider:
    def __init__(self, script: Sequence[str | Exception], *, name: str = "fake", model: str = "m1"):
        self.name = name
        self.model = model
        self._script = list(script)
        self.requests: list[list[ChatMessage]] = []

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        self.requests.append(list(messages))
        if not self._script:
            raise AssertionError(f"{self.name} was called more often than the script allows")
        step = self._script.pop(0)
        if isinstance(step, Exception):
            raise step
        return Reply(
            provider=self.name,
            model=self.model,
            text=step,
            prompt_tokens=10,
            completion_tokens=5,
            source="live",
        )
