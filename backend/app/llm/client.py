"""The LLM client (M2.2): send messages plus the expected answer shape (a pydantic model),
get back a checked object of that shape.

Steps of `complete(messages, OutputModel)`:
1. Add the shape to the system message: "answer with one JSON object matching this JSON
   Schema". Stating it in the prompt works on every provider (D-005: model-agnostic).
2. Send it through the provider (usually the fallback list) and time the call.
3. Check the answer with `OutputModel.model_validate_json`. This catches broken JSON and
   JSON of the wrong shape alike.
4. Not valid: ask once more, showing the model its answer and what was wrong (the
   repair). Still not valid: `InvalidOutputError`. Never more than 2 calls.

Every call is logged and returned as a `CallRecord` (provider, model, tokens, seconds),
so the run log (M5.4) and the eval can count them. Logs never contain prompts or answers:
they can quote CVs.
"""

import json
import logging
import time
from collections.abc import Callable, Sequence
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.llm.errors import InvalidOutputError
from app.llm.types import CallRecord, ChatMessage, LLMResult, Provider, Reply

logger = logging.getLogger(__name__)

SCHEMA_INSTRUCTION = (
    "Answer with one JSON object and nothing else (no text around it, no code fences). "
    "It must match this JSON Schema:\n{schema}"
)
REPAIR_INSTRUCTION = (
    "Your answer was not valid. Problems:\n{problems}\n"
    "Reply again with only the corrected JSON object, matching the schema."
)
MAX_LISTED_PROBLEMS = 10


class LLMClient:
    def __init__(self, provider: Provider, *, clock: Callable[[], float] = time.monotonic):
        self._provider = provider
        self._clock = clock  # replaced in tests

    def complete[T: BaseModel](
        self, messages: Sequence[ChatMessage], output_model: type[T]
    ) -> LLMResult[T]:
        ask = _with_schema(messages, output_model)
        calls: list[CallRecord] = []

        reply = self._call(ask, calls, "answer")
        try:
            return LLMResult(output_model.model_validate_json(reply.text), calls)
        except ValidationError as err:
            problems = _problems(err)

        repair = [
            *ask,
            ChatMessage(role="assistant", content=reply.text),
            ChatMessage(role="user", content=REPAIR_INSTRUCTION.format(problems=problems)),
        ]
        reply = self._call(repair, calls, "repair")
        try:
            return LLMResult(output_model.model_validate_json(reply.text), calls)
        except ValidationError as err:
            raise InvalidOutputError(output_model.__name__, _problems(err), reply.text) from err

    def _call(
        self,
        messages: list[ChatMessage],
        calls: list[CallRecord],
        purpose: Literal["answer", "repair"],
    ) -> Reply:
        start = self._clock()
        reply = self._provider.complete(messages)
        record = CallRecord(
            provider=reply.provider,
            model=reply.model,
            prompt_tokens=reply.prompt_tokens,
            completion_tokens=reply.completion_tokens,
            seconds=self._clock() - start,
            source=reply.source,
            purpose=purpose,
        )
        calls.append(record)
        logger.info(
            "LLM %s via %s/%s (%s): %.1f s, %s prompt + %s answer tokens",
            purpose,
            record.provider,
            record.model,
            record.source,
            record.seconds,
            record.prompt_tokens,
            record.completion_tokens,
        )
        return reply


def _with_schema(
    messages: Sequence[ChatMessage], output_model: type[BaseModel]
) -> list[ChatMessage]:
    """Put the schema in the (single) system message, so every provider sees it the same way."""
    instruction = SCHEMA_INSTRUCTION.format(schema=json.dumps(output_model.model_json_schema()))
    if messages and messages[0].role == "system":
        first = ChatMessage(role="system", content=f"{messages[0].content}\n\n{instruction}")
        return [first, *messages[1:]]
    return [ChatMessage(role="system", content=instruction), *messages]


def _problems(err: ValidationError) -> str:
    """Short list of what's wrong, without echoing the answer back (it can quote CVs)."""
    lines = []
    for item in err.errors(include_url=False, include_input=False)[:MAX_LISTED_PROBLEMS]:
        where = ".".join(str(part) for part in item["loc"]) or "(whole answer)"
        lines.append(f"- {where}: {item['msg']}")
    return "\n".join(lines)
