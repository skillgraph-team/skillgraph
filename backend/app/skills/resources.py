"""The learning resources list (M4.8, `data/resources.csv`): the only place a
recommendation may take a link from (M8.2's guardrail).

    resources = read_resources()
    resources_for("python", resources, language="fr")   # French first, then English

Each row: `skill_id`, `title`, `url` (https), `type` (course / docs / tutorial /
project_idea), `free` (yes / no), `language` (en / fr; no Arabic resources, D-030).
A resource's `id` is its row number ("r1" is the first row), so an agent can choose one
without ever writing a link.
"""

import csv
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.db.values import Language

RESOURCES_FILE = Path(__file__).parent / "data" / "resources.csv"
ResourceType = Literal["course", "docs", "tutorial", "project_idea"]


class Resource(BaseModel):
    id: str
    skill_id: str
    title: str
    url: str
    type: ResourceType
    free: bool
    language: str


@cache
def read_resources(path: Path = RESOURCES_FILE) -> tuple[Resource, ...]:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return tuple(
        Resource(
            id=f"r{i}",
            skill_id=row["skill_id"],
            title=row["title"],
            url=row["url"],
            type=row["type"],
            free=row["free"] == "yes",
            language=row["language"],
        )
        for i, row in enumerate(rows, start=1)
    )


def resources_for(
    skill_id: str, resources: Sequence[Resource], *, language: Language, limit: int = 4
) -> list[Resource]:
    """The skill's resources, free ones first, then the user's language before others
    (English before French for an Arabic interface: there are no Arabic resources), then
    in the file's order. At most `limit`."""
    preferred = [language, "en"]

    def rank(r: Resource) -> tuple[int, int]:
        lang = preferred.index(r.language) if r.language in preferred else len(preferred)
        return (0 if r.free else 1, lang)

    own = [r for r in resources if r.skill_id == skill_id]
    return sorted(own, key=rank)[:limit]
