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
The posting's original `url` is always kept, with its source.

Quality (M13.5, app/opportunities/quality.py):
- a posting failing the minimum standard (short text, no skill found) is skipped
  (`incomplete`);
- a new posting that is the same as one already here from another source (same
  employer, title, nearly the same text) is merged: not added (`duplicates`);
- **unknown expiry:** sources don't give a closing date, so every posting seen in a run
  is open until `UNKNOWN_EXPIRY_DAYS` after that run; one the source stops listing
  closes by itself (the visibility rule, app/opportunities/visibility.py).
Flushes but never commits.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.opportunities.quality import quality_problems, same_posting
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


UNKNOWN_EXPIRY_DAYS = 30


class ImportCounts(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    duplicates: int = 0
    incomplete: int = 0


FIELDS = ("title", "organization", "kind", "location", "description", "language", "url")


def import_postings(
    session: Session,
    source: str,
    postings: Sequence[ImportedPosting],
    *,
    today: date | None = None,
) -> ImportCounts:
    counts = ImportCounts()
    index = load_index(session)
    closes_on = (today or datetime.now(UTC).date()) + timedelta(days=UNKNOWN_EXPIRY_DAYS)
    known = {
        row.external_id: row
        for row in session.scalars(select(Opportunity).where(Opportunity.source == source))
    }
    others = list(
        session.scalars(
            select(Opportunity).where((Opportunity.source != source) | Opportunity.source.is_(None))
        )
    )
    for posting in postings:
        found = find_requirements(posting.description, index)
        if quality_problems(posting.description, len(found.skills)):
            counts.incomplete += 1
            continue
        row = known.get(posting.external_id)
        if row is None:
            if any(same_posting(posting, other) for other in others):
                counts.duplicates += 1
                continue
            row = Opportunity(source=source, status="approved", **posting.model_dump())
            session.add(row)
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
            counts.updated += 1
        else:
            counts.unchanged += 1
            row.closes_on = closes_on
            continue
        row.closes_on = closes_on
        session.flush()
        save_requirements(session, row.id, found, produced_by="rules")
    session.flush()
    return counts
