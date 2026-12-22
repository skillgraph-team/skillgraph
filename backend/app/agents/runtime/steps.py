"""The shape of one agent step (M5.1): the LLM answers each turn with exactly

    {"action": "final_answer", "answer": {...the agent's answer model...}}

`step_model(definition)` builds that shape for one agent: `answer` must match its
answer model. The LLM client checks every step against it (and repairs once), so a
final answer of the wrong shape never reaches the loop.
"""

from typing import Any, Literal

from pydantic import BaseModel, RootModel

from app.agents.runtime.definition import AgentDefinition


class FinalAnswer[A: BaseModel](BaseModel):
    action: Literal["final_answer"]
    answer: A


def step_model(definition: AgentDefinition[Any]) -> type[RootModel[Any]]:
    final: Any = FinalAnswer[definition.answer_model]  # type: ignore[name-defined]
    return RootModel[final]
