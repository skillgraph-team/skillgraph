"""The shape of one agent step (M5.1): the LLM answers each turn with exactly one of

    {"action": "call_tool", "tool": "<name>", "arguments": {...}}
    {"action": "final_answer", "answer": {...the agent's answer model...}}

`step_model(definition)` builds that shape for one agent: `answer` must match its
answer model. The LLM client checks every step against it (and repairs once), so a
final answer of the wrong shape never reaches the loop. `tool` can be any name: the loop
refuses tools the agent wasn't given with a clear message (M5.2, T-188). An agent with
no tools only has the `final_answer` shape.

Tool calls use this JSON protocol rather than a provider's own "function calling"
feature, so every provider works the same way (D-005, model-agnostic; T-182).
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, JsonValue, RootModel

from app.agents.runtime.definition import AgentDefinition


class CallTool(BaseModel):
    action: Literal["call_tool"]
    tool: str
    arguments: dict[str, JsonValue] = Field(default_factory=dict)


class FinalAnswer[A: BaseModel](BaseModel):
    action: Literal["final_answer"]
    answer: A


def step_model(definition: AgentDefinition[Any]) -> type[RootModel[Any]]:
    final: Any = FinalAnswer[definition.answer_model]  # type: ignore[name-defined]
    if not definition.tools:
        return RootModel[final]
    step: Any = Annotated[CallTool | final, Field(discriminator="action")]
    return RootModel[step]
