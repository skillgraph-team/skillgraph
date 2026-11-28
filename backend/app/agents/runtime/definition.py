"""What an agent is (M5.1): a name, instructions, the tools it may use, the shape of its
final answer, and its limits. Plain data: the loop (`loop.py`) runs it.

    VERDICT_AGENT = AgentDefinition(
        name="evidence",
        instructions="Judge each piece of evidence ...",
        answer_model=EvidenceJudgements,
        tools=(get_evidence_tool,),
        max_steps=4,
    )

A `Tool` is a typed function: its input is checked against `input_model` before it runs,
and it returns a pydantic object, which is sent back to the LLM as JSON. Tools only
read (CLAUDE.md "Architecture"). Which agent may have which tool: `permissions.py`.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.agents.runtime.messages import AgentName
from app.agents.runtime.permissions import check_allowed

_CODE = re.compile(r"^[a-z][a-z0-9_]*$")

DEFAULT_MAX_STEPS = 5
"""LLM turns per run. A turn is one answer (plus its one repair, if needed)."""
DEFAULT_MAX_TOKENS = 40_000
"""Prompt + answer tokens over the whole run. Each turn resends the conversation so far."""


@dataclass(frozen=True)
class Tool[I: BaseModel, O: BaseModel]:
    name: str
    description: str
    input_model: type[I]
    run: Callable[[I], O]

    def __post_init__(self) -> None:
        if not _CODE.match(self.name):
            raise ValueError(f"tool name must be a snake_case code, got {self.name!r}")


@dataclass(frozen=True)
class AgentDefinition[A: BaseModel]:
    name: AgentName
    instructions: str
    answer_model: type[A]
    tools: tuple[Tool[Any, Any], ...] = ()
    max_steps: int = DEFAULT_MAX_STEPS
    max_tokens: int = DEFAULT_MAX_TOKENS

    def __post_init__(self) -> None:
        if self.max_steps < 1 or self.max_tokens < 1:
            raise ValueError("max_steps and max_tokens must be at least 1")
        names = [t.name for t in self.tools]
        duplicates = sorted({n for n in names if names.count(n) > 1})
        if duplicates:
            raise ValueError(f"tool names must be unique: {', '.join(duplicates)}")
        check_allowed(self.name, names)  # M5.2: only tools TOOL_PERMISSIONS allows

    def tool(self, name: str) -> Tool[Any, Any] | None:
        return next((t for t in self.tools if t.name == name), None)
