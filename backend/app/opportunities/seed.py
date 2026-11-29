"""Loads the curated postings into the `opportunities` table (M7.1). This is the only way
to add a posting in the MVP: there is no admin role or admin endpoint.

    cd backend && uv run python -m app.opportunities.seed [--file <postings.json>]

The seed file is `backend/eval/data/opportunities/postings.json` (M1.7): the same file
the evaluation matches against, so the app and the eval can't drift apart (T-238). Its
format is described in that folder's README.

Loading is safe to repeat: the table ends up matching the file. A posting is recognized
by its **title and organization** (the table has no other stable key, T-249), so it is
updated in place and keeps its id; a posting that left the file is deleted, with its
requirements and matches (ON DELETE CASCADE). Changing a posting's title or organization
in the file therefore replaces it with a new one. A posting whose text changed loses
its requirements, since they were extracted from the old text: run
`python -m app.opportunities.extract` again (M7.2).

Like the services, `load_seed` flushes but never commits; the command commits.
"""

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.db.values import OpportunityKind

SEED_FILE = (
    Path(__file__).resolve().parents[2] / "eval" / "data" / "opportunities" / "postings.json"
)


class Posting(BaseModel):
    """One posting in the seed file. `id` (o01, …) names it in the eval's relevance labels;
    `source` says whether it was made up or collected. Neither is stored."""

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

    @property
    def key(self) -> tuple[str, str]:
        return (self.title, self.organization)


class DuplicatePostingError(Exception):
    """Two postings in the seed file have the same title and organization."""


class SeedCounts(BaseModel):
    added: int
    updated: int
    removed: int


def read_seed(path: Path = SEED_FILE) -> list[Posting]:
    postings = TypeAdapter(list[Posting]).validate_json(path.read_text(encoding="utf-8"))
    keys = [p.key for p in postings]
    duplicates = {k for k in keys if keys.count(k) > 1}
    if duplicates:
        raise DuplicatePostingError(sorted(duplicates))
    return postings


def load_seed(session: Session, postings: list[Posting]) -> SeedCounts:
    existing = {(o.title, o.organization): o for o in session.scalars(select(Opportunity))}
    wanted = {p.key for p in postings}
    added = updated = 0
    for posting in postings:
        row = existing.get(posting.key)
        if row is None:
            session.add(Opportunity(**posting.row()))
            added += 1
        else:
            if row.description != posting.description:
                # extracted from the old text: re-run app.opportunities.extract
                session.execute(
                    delete(OpportunityRequirement).where(
                        OpportunityRequirement.opportunity_id == row.id
                    )
                )
            for field, value in posting.row().items():
                setattr(row, field, value)
            updated += 1
    removed = [row for key, row in existing.items() if key not in wanted]
    for row in removed:
        session.delete(row)
    session.flush()
    return SeedCounts(added=added, updated=updated, removed=len(removed))


def main() -> None:
    from app.db.session import SessionLocal

    parser = argparse.ArgumentParser(prog="python -m app.opportunities.seed")
    parser.add_argument("--file", type=Path, default=SEED_FILE)
    args = parser.parse_args()
    with SessionLocal() as session:
        counts = load_seed(session, read_seed(args.file))
        session.commit()
    print(f"Postings: {counts.added} added, {counts.updated} updated, {counts.removed} removed")


if __name__ == "__main__":
    main()
