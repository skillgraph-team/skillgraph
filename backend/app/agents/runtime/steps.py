"""The shape of one agent step (M5.1): the LLM answers each turn with exactly one of

    {"action": "call_tool", "tool": "<name>", "arguments": {...}}
    {"action": "final_answer", "answer": {...the agent's answer model...}}

`step_model(definition)` builds that shape for one agent: `tool` may only be one of the
agent's own tool names, and `answer` must match its answer model. The LLM client checks
every step against it (and repairs once), so a step naming another tool, or a final
answer of the wrong shape, never reaches the loop.

Tool calls use this JSON protocol rather than a provider's own "function calling"
feature, so every provider works the same way (D-005, model-agnostic; T-182).
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, JsonValue, RootModel, create_model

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
    names: Any = Literal[tuple(t.name for t in definition.tools)]
    call: Any = create_model("CallTool", __base__=CallTool, tool=(names, ...))
    step: Any = Annotated[call | final, Field(discriminator="action")]
    return RootModel[step]
