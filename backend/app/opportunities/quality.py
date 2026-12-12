"""Posting quality checks (M13.5): duplicates and a minimum standard.

- `same_posting(a, b)`: two postings are the same when the employer and title match
  (accents, case and spacing ignored) and their texts are at least `SIMILAR` alike
  (difflib's ratio on the first 3,000 characters, normalized the same way).
- `quality_problems(text, skills_found)`: `short_description` under `MIN_TEXT`
  characters, `no_skills_found` when the rules find no skill in it. An import with a
  problem is skipped; an employer's submission shows it to moderators.
"""

from difflib import SequenceMatcher
from typing import Protocol

from app.skills.normalize import normalize

SIMILAR = 0.9
MIN_TEXT = 200
COMPARED = 3_000


class PostingLike(Protocol):
    organization: str
    title: str
    description: str


def _key(text: str) -> str:
    return " ".join(normalize(text).split())


def same_posting(a: PostingLike, b: PostingLike) -> bool:
    if (_key(a.organization), _key(a.title)) != (_key(b.organization), _key(b.title)):
        return False
    first, second = _key(a.description)[:COMPARED], _key(b.description)[:COMPARED]
    return SequenceMatcher(None, first, second).ratio() >= SIMILAR


def quality_problems(text: str, skills_found: int | None = None) -> list[str]:
    problems = []
    if len(text.strip()) < MIN_TEXT:
        problems.append("short_description")
    if skills_found == 0:
        problems.append("no_skills_found")
    return problems
