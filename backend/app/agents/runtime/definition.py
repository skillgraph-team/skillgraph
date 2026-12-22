"""What an agent is (M5.1): a name, instructions, the shape of its final answer, and its
limits. Plain data: the loop (`loop.py`) runs it.

    VERDICT_AGENT = AgentDefinition(
        name="evidence",
        instructions="Judge each piece of evidence ...",
        answer_model=EvidenceJudgements,
        max_steps=3,
    )

An agent gets everything it needs in its context: it can't look anything up or act
(CLAUDE.md "Architecture", T-453).
"""

from dataclasses import dataclass

from pydantic import BaseModel

from app.agents.runtime.messages import AgentName

DEFAULT_MAX_STEPS = 5
"""LLM turns per run. A turn is one answer (plus its one repair, if needed)."""
DEFAULT_MAX_TOKENS = 40_000
"""Prompt + answer tokens over the whole run. Each turn resends the conversation so far."""


@dataclass(frozen=True)
class AgentDefinition[A: BaseModel]:
    name: AgentName
    instructions: str
    answer_model: type[A]
    max_steps: int = DEFAULT_MAX_STEPS
    max_tokens: int = DEFAULT_MAX_TOKENS

    def __post_init__(self) -> None:
        if self.max_steps < 1 or self.max_tokens < 1:
            raise ValueError("max_steps and max_tokens must be at least 1")
