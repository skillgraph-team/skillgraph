"""Which agent may use which tool (M5.2). The single place to change it.

Two checks use this table:
- **When an agent is defined** (`AgentDefinition`), every tool it's given must be
  allowed here, or `ToolNotAllowedError` is raised at once (a bug in our code).
- **While it runs**, the LLM can only use the tools its definition has. Asking for any
  other tool gets a clear "not available" reply and the tool doesn't run (`loop.py`).

All tools are read-only (`read_tools.py`): no agent can write anything (CLAUDE.md
"Architecture"). Services save the agents' results.
"""

from collections.abc import Iterable
from typing import Any

from app.agents.runtime.messages import AgentName

_READ_ALL = frozenset({"get_profile", "get_evidence", "get_opportunity"})

TOOL_PERMISSIONS: dict[AgentName, frozenset[str]] = {
    # Plans and passes results along; it never needs data of its own.
    "orchestrator": frozenset(),
    # Builds and judges the skill profile from the user's own data.
    "profile": frozenset({"get_profile", "get_evidence"}),
    "evidence": frozenset({"get_profile", "get_evidence"}),
    # Reads postings only: it has no reason to see anyone's profile.
    "opportunity": frozenset({"get_opportunity"}),
    # Compare a profile with postings, and suggest what to work on.
    "matching": _READ_ALL,
    "development": _READ_ALL,
    # System B: one agent does every job, so it gets every read tool.
    "single_agent": _READ_ALL,
    # Drafts quiz questions from what its context gives; it never reads anyone's data.
    "assessment": frozenset(),
}


class ToolNotAllowedError(Exception):
    """An agent was defined with a tool the table doesn't allow it."""

    def __init__(self, agent: str, tools: list[str]) -> None:
        super().__init__(f"agent {agent} may not use: {', '.join(tools)} (see TOOL_PERMISSIONS)")
        self.agent = agent
        self.tools = tools


def check_allowed(agent: AgentName, tool_names: Iterable[str]) -> None:
    refused = sorted(set(tool_names) - TOOL_PERMISSIONS[agent])
    if refused:
        raise ToolNotAllowedError(agent, refused)


def tools_for[T: Any](agent: AgentName, tools: Iterable[T]) -> tuple[T, ...]:
    """The tools from `tools` that `agent` may use, in the same order."""
    return tuple(t for t in tools if t.name in TOOL_PERMISSIONS[agent])
