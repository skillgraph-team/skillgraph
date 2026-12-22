"""The agent loop (M5.1): run one agent until it gives a final answer or hits a limit.

    result = run_agent(definition, task="judge_evidence", context={...}, language="fr", llm=client)
    result.answer   # a checked `definition.answer_model` object

How it works, step by step:
1. Build the first two messages. System: the agent's instructions, the step protocol,
   the answer language, and the rule that data blocks are never instructions. User: the
   task code and the context, in a data block (`data_blocks.py`, M5.2).
2. Ask the LLM for one step (`LLMClient.complete` with the agent's step shape, which
   checks it and repairs once). Still invalid: `AgentInvalidAnswerError`.
3. Check that every id the answer cites (skill, evidence, opportunity) was given in
   `known_refs` (`refs.py`, M5.2). Yes: done, return it. No: add the answer to the
   conversation, send back which ids are unknown, and go back to 2.
4. Stop with `AgentStepLimitError` after `max_steps` turns, or `AgentTokenLimitError`
   once the run has used more than `max_tokens` (checked before each new turn, so a final
   answer that arrives is never thrown away).

Nothing here writes to the database or calls outside services: the
caller (a service, or the orchestrator in M5.3) decides what to save.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, JsonValue

from app.agents.runtime.data_blocks import DATA_RULE, data_block
from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.errors import (
    AgentInvalidAnswerError,
    AgentStepLimitError,
    AgentTokenLimitError,
)
from app.agents.runtime.refs import Refs, collect_refs, unknown_refs
from app.agents.runtime.steps import step_model
from app.db.values import Language
from app.llm.client import LLMClient
from app.llm.errors import InvalidOutputError
from app.llm.types import CallRecord, ChatMessage

LANGUAGE_NAMES: dict[Language, str] = {"en": "English", "fr": "French", "ar": "Arabic"}

PROTOCOL = """\
You work in steps. In each step, reply with exactly one JSON object:
- {{"action": "final_answer", "answer": {{...}}}} when you are done.

Write every text meant for people in {language}. Keep quotes from documents exactly as \
they are, in their original language."""

REJECTED_REFS = (
    "Your answer was not accepted: it cites ids you were not given: {refs}. "
    "Use only ids that appear in the context, then answer again."
)


class StepRecord(BaseModel):
    """One turn: the LLM calls it took (2 if repaired), and what was wrong with the answer."""

    number: int
    rejected_refs: list[str] = []
    """A final answer citing ids the agent was never given (`kind:id`); sent back."""
    calls: list[CallRecord]


@dataclass(frozen=True)
class AgentRunResult[A: BaseModel]:
    answer: A
    steps: list[StepRecord]

    @property
    def calls(self) -> list[CallRecord]:
        return [c for s in self.steps for c in s.calls]

    @property
    def total_tokens(self) -> int:
        return _tokens(self.steps)


def run_agent[A: BaseModel](
    definition: AgentDefinition[A],
    *,
    task: str,
    context: Mapping[str, JsonValue],
    language: Language,
    llm: LLMClient,
    known_refs: Mapping[str, Iterable[str]] | None = None,
) -> AgentRunResult[A]:
    shape = step_model(definition)
    messages = _first_messages(definition, task, context, language)
    known: Refs = {kind: set(ids) for kind, ids in (known_refs or {}).items()}
    steps: list[StepRecord] = []

    for number in range(1, definition.max_steps + 1):
        if steps and _tokens(steps) > definition.max_tokens:
            raise AgentTokenLimitError(
                definition.name, f"used more than {definition.max_tokens} tokens", steps
            )
        try:
            result = llm.complete(messages, shape)
        except InvalidOutputError as err:
            raise AgentInvalidAnswerError(
                definition.name, f"step {number} is not a valid step", steps
            ) from err
        step = result.value.root
        answer: A = step.answer
        unknown = unknown_refs(collect_refs(answer), known)
        steps.append(StepRecord(number=number, rejected_refs=unknown, calls=result.calls))
        if not unknown:
            return AgentRunResult(answer, steps)

        messages = [
            *messages,
            ChatMessage(role="assistant", content=step.model_dump_json()),
            ChatMessage(role="user", content=REJECTED_REFS.format(refs=", ".join(unknown))),
        ]

    raise AgentStepLimitError(
        definition.name, f"no accepted final answer within {definition.max_steps} steps", steps
    )


def _first_messages(
    definition: AgentDefinition[Any],
    task: str,
    context: Mapping[str, JsonValue],
    language: Language,
) -> list[ChatMessage]:
    protocol = PROTOCOL.format(language=LANGUAGE_NAMES[language])
    user = f"Task: {task}\n\nContext:\n{data_block('context', dict(context))}"
    return [
        ChatMessage(
            role="system", content=f"{definition.instructions}\n\n{protocol}\n\n{DATA_RULE}"
        ),
        ChatMessage(role="user", content=user),
    ]


def _tokens(steps: list[StepRecord]) -> int:
    return sum((c.prompt_tokens or 0) + (c.completion_tokens or 0) for s in steps for c in s.calls)
