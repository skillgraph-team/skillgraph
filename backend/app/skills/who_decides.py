"""Who decides each piece of evidence in an agents' build (M18.8, D-049): the fixed rules
(app/skills/judge.py) or the Evidence Agent.

`rules_decide(type, location)` looks the type up in `DECIDED_BY_RULES`:

- **The rules:** what is a fact. Context types are always weak, a skill the person added
  always supports, a language share is a number, and self-tests, confirmations (D-040) and
  checked certificate links (D-043) have their result.
- **The agent:** what has to be read. Sentences of a CV, a project or a portfolio, and a
  certificate whose link nobody could check.
- **Code** (`repo_code`) is split by the facts in its location. The rules decide when a fact
  fails (someone else's file, a fork, an import never used...) or when the use is clear
  (`clear_code`). The rest is doubtful, and the agent reads it.

Another field (mathematics, biology) adds its own evidence types: each gets one line here,
and its rules in `judge`. A test checks that no type is forgotten.

Not the same as `rules_only` (app/agents/evidence.py): evidence no agent may ever judge,
which matching leaves out too. What is decided here is still used in matching.
"""

from collections.abc import Callable, Mapping
from typing import Any

from app.db.values import EvidenceType
from app.skills.status_rules import MIN_CODE_LINES, code_link_problem, trivial_code

CHECKED_LINK = frozenset({"checked", "mismatch"})
"""A certificate's `link_status` when the issuer's page answered."""
CLEAR_USES = 2
CLEAR_CODE_LINES = 2 * MIN_CODE_LINES
"""Fewer lines aren't trivial (`MIN_CODE_LINES`), but too few to be sure."""


def clear_code(location: dict[str, Any]) -> bool:
    """The code clearly uses the skill: more than once, in a file with enough code that
    isn't a project tool's starter file. A short configuration file isn't trivial, a few
    lines are normal there, but it isn't clear either: the agent reads it. Without a count of
    the uses, nothing is clear; evidence from before M18.9 has no `config_lines`."""
    lines = location.get("code_lines", location.get("config_lines", CLEAR_CODE_LINES))
    return (
        code_link_problem(location) is None
        and not trivial_code(location)
        and (location.get("uses") or 0) >= CLEAR_USES
        and lines >= CLEAR_CODE_LINES
        and location.get("own_lines") is None
    )


def _always(location: dict[str, Any]) -> bool:
    return True


def _never(location: dict[str, Any]) -> bool:
    return False


def _link_was_checked(location: dict[str, Any]) -> bool:
    return location.get("link_status") in CHECKED_LINK


def _code_is_settled(location: dict[str, Any]) -> bool:
    fails = code_link_problem(location) is not None or trivial_code(location)
    return fails or clear_code(location)


DECIDED_BY_RULES: Mapping[EvidenceType, Callable[[dict[str, Any]], bool]] = {
    "cv_skills_list": _never,
    "cv_summary": _never,
    "cv_experience": _never,
    "cv_project": _never,
    "manual_project": _never,
    "portfolio_project": _never,
    "certificate": _link_was_checked,
    "repo_code": _code_is_settled,
    "repo_language": _always,
    "repo_dependency": _always,
    "repo_readme": _always,
    "cv_education": _always,
    "user_added": _always,
    "self_test": _always,
    "assessment": _always,
}
"""Evidence type -> whether the rules decide a piece with this location."""


def rules_decide(type_: EvidenceType, location: dict[str, Any]) -> bool:
    return DECIDED_BY_RULES[type_](location)
