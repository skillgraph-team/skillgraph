"""What every check on a code file returns (M18.3): a `Hit` per skill, and the small helpers
the checks share. Also `RepoFacts`, what the rest of the repo says."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.skills.code_text import CodeText


@dataclass
class Hit:
    skill_id: str
    uses: int
    lines: list[int]
    """Line numbers (from 1) that can be quoted, the best first."""
    names: frozenset[str] = frozenset()
    """What the file calls the skill (`pd`, and `df` made from it), when an import says so."""


@dataclass(frozen=True)
class RepoFacts:
    """For signs that mean something only with the rest of the repo."""

    react: bool = False
    jest: bool = False
    tailwind: bool = False
    """Set up for Tailwind, and Bootstrap isn't there."""
    bootstrap: bool = False
    """Bootstrap is a package of the repo, or one of its pages links its style file."""
    python_modules: frozenset[str] = field(default_factory=frozenset)
    """Names of the repo's own Python files and folders."""


def matches(source: CodeText, pattern: re.Pattern[str]) -> list[int]:
    """The line of each match in the code, in order."""
    return [source.line_at(m.start()) for m in pattern.finditer(source.code)]


def hits_of(skill_ids: str, lines: list[int]) -> list[Hit]:
    """One hit for each skill (separated by spaces), or none without lines."""
    unique = list(dict.fromkeys(lines))
    return [Hit(skill_id, len(lines), unique) for skill_id in skill_ids.split()] if lines else []


def merged(hits: Iterable[Hit]) -> dict[str, Hit]:
    """One hit per skill: the uses added up, all the lines, in the order found."""
    out: dict[str, Hit] = {}
    for hit in hits:
        known = out.get(hit.skill_id)
        if known is None:
            out[hit.skill_id] = Hit(hit.skill_id, hit.uses, list(hit.lines), hit.names)
        elif hit.uses and not known.uses:  # a real use is a better quote than an import
            out[hit.skill_id] = Hit(hit.skill_id, hit.uses, hit.lines + known.lines)
        else:
            known.uses += hit.uses
            known.lines = list(dict.fromkeys(known.lines + hit.lines))
    return out
