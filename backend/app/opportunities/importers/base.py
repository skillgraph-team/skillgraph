"""Saving imported postings (M13.4, D-022), the same for every source.

An importer gives `ImportedPosting`s (already normalized: a student role, in English or
French, text without HTML). `import_postings(session, source, postings)`:
- a posting not seen before (by `source` + `external_id`) is added as **approved** (the
  source is one D-022 chose; moderation is for employers' own submissions), dated
  `posted_on`, and its requirements are read with the rules at once, so matching can
  use it; the Opportunity Agent reads it on the next `extract --system agent`, like the
  curated postings;
- a known one whose title, text, place or kind changed is updated and read again; its
  agent requirements are dropped, since they described the old text;
- anything else is left as is.
The posting's original `url` is always kept, with its source. Flushes but never commits.
"""

from collections.abc import Sequence
from datetime import date
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.services.opportunity_requirements import save_requirements
from app.skills.index import load_index
from app.skills.posting_finder import find_requirements


class ImportedPosting(BaseModel):
    external_id: str
    title: str
    organization: str
    kind: Literal["internship", "job"]
    location: str | None
    description: str
    language: Literal["en", "fr"]
    url: str
    posted_on: date | None


class ImportCounts(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0


FIELDS = ("title", "organization", "kind", "location", "description", "language", "url")


def import_postings(
    session: Session, source: str, postings: Sequence[ImportedPosting]
) -> ImportCounts:
    counts = ImportCounts()
    index = load_index(session)
    known = {
        row.external_id: row
        for row in session.scalars(select(Opportunity).where(Opportunity.source == source))
    }
    for posting in postings:
        row = known.get(posting.external_id)
        if row is None:
            row = Opportunity(source=source, status="approved", **posting.model_dump())
            session.add(row)
            session.flush()
            known[posting.external_id] = row
            counts.created += 1
        elif any(getattr(row, f) != getattr(posting, f) for f in FIELDS):
            for field in FIELDS:
                setattr(row, field, getattr(posting, field))
            session.execute(
                delete(OpportunityRequirement).where(
                    OpportunityRequirement.opportunity_id == row.id
                )
            )
            session.flush()
            counts.updated += 1
        else:
            counts.unchanged += 1
            continue
        save_requirements(
            session, row.id, find_requirements(row.description, index), produced_by="rules"
        )
    return counts
