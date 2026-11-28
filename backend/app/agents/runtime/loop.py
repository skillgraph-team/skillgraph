"""The agent loop (M5.1): run one agent until it gives a final answer or hits a limit.

    result = run_agent(definition, task="judge_evidence", context={...}, language="fr", llm=client)
    result.answer   # a checked `definition.answer_model` object

How it works, step by step:
1. Build the first two messages. System: the agent's instructions, the step protocol,
   its tools (name, description, argument schema), and the answer language. User: the
   task code and the context as JSON.
2. Ask the LLM for one step (`LLMClient.complete` with the agent's step shape, which
   checks it and repairs once). Still invalid: `AgentInvalidAnswerError`.
3. `final_answer`: done, return it.
4. `call_tool`: check the arguments against the tool's input model. Valid: run the tool
   and send its result back as JSON. Invalid: don't run it, send back what's wrong.
   Either way, add the step to the conversation and go back to 2.
5. Stop with `AgentStepLimitError` after `max_steps` turns, or `AgentTokenLimitError`
   once the run has used more than `max_tokens` (checked before each new turn, so a final
   answer that arrives is never thrown away).

Nothing here writes to the database or calls outside services: the tools only read, and
the caller (a service, or the orchestrator in M5.3) decides what to save.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, JsonValue, ValidationError

from app.agents.runtime.definition import AgentDefinition, Tool
from app.agents.runtime.errors import (
    AgentInvalidAnswerError,
    AgentStepLimitError,
    AgentTokenLimitError,
    AgentToolError,
)
from app.agents.runtime.steps import CallTool, step_model
from app.db.values import Language
from app.llm.client import LLMClient
from app.llm.errors import InvalidOutputError
from app.llm.types import CallRecord, ChatMessage

LANGUAGE_NAMES: dict[Language, str] = {"en": "English", "fr": "French", "ar": "Arabic"}

PROTOCOL = """\
You work in steps. In each step, reply with exactly one JSON object:
{call_tool}- {{"action": "final_answer", "answer": {{...}}}} when you are done.

Write every text meant for people in {language}. Keep quotes from documents exactly as \
they are, in their original language."""

TOOL_LINE = (
    '- {{"action": "call_tool", "tool": "<name>", "arguments": {{...}}}} to use a tool. '
    "You will get its result in the next message. Tools:\n{tools}\n"
)


class StepRecord(BaseModel):
    """One turn: what the LLM chose, and the LLM calls it took (2 if repaired)."""

    number: int
    action: Literal["call_tool", "final_answer"]
    tool: str | None = None
    arguments_valid: bool | None = None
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
) -> AgentRunResult[A]:
    shape = step_model(definition)
    messages = _first_messages(definition, task, context, language)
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

        if not isinstance(step, CallTool):
            steps.append(StepRecord(number=number, action="final_answer", calls=result.calls))
            answer: A = step.answer
            return AgentRunResult(answer, steps)

        tool = definition.tool(step.tool)
        record = StepRecord(number=number, action="call_tool", tool=tool.name, calls=result.calls)
        steps.append(record)
        if number == definition.max_steps:
            break  # no turn left to read the result, so don't run the tool
        reply, record.arguments_valid = _run_tool(definition, tool, step, steps)
        messages = [
            *messages,
            ChatMessage(role="assistant", content=step.model_dump_json()),
            ChatMessage(role="user", content=reply),
        ]

    raise AgentStepLimitError(
        definition.name, f"no final answer within {definition.max_steps} steps", steps
    )


def _run_tool(
    definition: AgentDefinition[Any], tool: Tool[Any, Any], step: CallTool, steps: list[StepRecord]
) -> tuple[str, bool]:
    """Returns the message for the LLM and whether the arguments were valid."""
    try:
        arguments = tool.input_model.model_validate(step.arguments)
    except ValidationError as err:
        problems = "\n".join(
            f"- {'.'.join(str(p) for p in e['loc']) or '(arguments)'}: {e['msg']}"
            for e in err.errors(include_url=False, include_input=False)
        )
        return (
            f"Tool {tool.name} was not run: its arguments are not valid.\n{problems}\n"
            "Call it again with valid arguments, or give your final answer.",
            False,
        )
    try:
        output = tool.run(arguments)
    except Exception as err:
        raise AgentToolError(definition.name, tool.name, steps) from err
    return f"Result of tool {tool.name}:\n{output.model_dump_json()}", True


def _first_messages(
    definition: AgentDefinition[Any],
    task: str,
    context: Mapping[str, JsonValue],
    language: Language,
) -> list[ChatMessage]:
    tools = "\n".join(
        f"  - {t.name}: {t.description} Arguments schema: "
        f"{json.dumps(t.input_model.model_json_schema())}"
        for t in definition.tools
    )
    protocol = PROTOCOL.format(
        call_tool=TOOL_LINE.format(tools=tools) if definition.tools else "",
        language=LANGUAGE_NAMES[language],
    )
    user = f"Task: {task}\n\nContext (JSON):\n{json.dumps(dict(context), ensure_ascii=False)}"
    return [
        ChatMessage(role="system", content=f"{definition.instructions}\n\n{protocol}"),
        ChatMessage(role="user", content=user),
    ]


def _tokens(steps: list[StepRecord]) -> int:
    return sum((c.prompt_tokens or 0) + (c.completion_tokens or 0) for s in steps for c in s.calls)
