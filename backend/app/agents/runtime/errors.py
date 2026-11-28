"""Why an agent run stopped without an answer (M5.1). Each error has a `code` (what the
API and the envelope's `TaskError` carry), the agent's name, and the steps done so far,
for the run log (M5.4).

Provider outages (`app.llm.errors.ProviderUnavailableError` and friends) are not wrapped:
they pass through unchanged, so the orchestrator (M5.3) can tell "retry later" apart
from "this agent misbehaved".
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.agents.runtime.loop import StepRecord


class AgentError(Exception):
    code = "agent_error"

    def __init__(self, agent: str, message: str, steps: "list[StepRecord]") -> None:
        super().__init__(f"agent {agent}: {message}")
        self.agent = agent
        self.steps = steps


class AgentStepLimitError(AgentError):
    """No final answer within `max_steps` turns."""

    code = "agent_step_limit"


class AgentTokenLimitError(AgentError):
    """The run used more than `max_tokens` before giving a final answer."""

    code = "agent_token_limit"


class AgentInvalidAnswerError(AgentError):
    """A step didn't match the step shape, even after the client's one repair attempt."""

    code = "agent_invalid_answer"


class AgentToolError(AgentError):
    """A tool raised an error while running. The original error is the `__cause__`."""

    code = "agent_tool_failed"

    def __init__(self, agent: str, tool: str, steps: "list[StepRecord]") -> None:
        super().__init__(agent, f"tool {tool} failed", steps)
        self.tool = tool
