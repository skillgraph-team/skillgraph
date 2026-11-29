"""Loads the curated postings and the profile × posting relevance labels (M1.7).

- `postings.json`: the postings. They are the matching test set **and** the seed the
  app loads into the `opportunities` table (M7.1): `Posting.row()` gives exactly the
  column values. `source` says whether a posting was made up or collected by hand.
- `relevance.json`: pairs of a test profile (eval/data/profiles/) and a posting, each
  labeled relevant or not, with a one-line reason. The answer key for matching
  precision. How both were written: eval/data/opportunities/README.md.
"""

from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter

from app.db.values import OpportunityKind

OPPORTUNITIES_DIR = Path(__file__).parent / "data" / "opportunities"
POSTINGS_FILE = OPPORTUNITIES_DIR / "postings.json"
RELEVANCE_FILE = OPPORTUNITIES_DIR / "relevance.json"


class Posting(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    source: Literal["made_up", "collected"]
    title: str
    organization: str
    kind: OpportunityKind
    location: str | None
    language: Literal["en", "fr"]
    url: str | None
    posted_on: date | None
    description: str

    def row(self) -> dict[str, Any]:
        """The values for one `opportunities` row (the database makes its own id)."""
        return self.model_dump(exclude={"id", "source"})


class RelevanceLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    posting_id: str
    relevant: bool
    reason: str


def load_postings(path: Path = POSTINGS_FILE) -> list[Posting]:
    return TypeAdapter(list[Posting]).validate_json(path.read_text(encoding="utf-8"))


def load_relevance(path: Path = RELEVANCE_FILE) -> list[RelevanceLabel]:
    return TypeAdapter(list[RelevanceLabel]).validate_json(path.read_text(encoding="utf-8"))
