"""Reads the postings students may see (M7.1): curated ones loaded by
app/opportunities/seed.py, and approved employer postings (M13.3).

`list_opportunities` returns every visible posting (app/opportunities/visibility.py)
without its text, newest first (then by title); `get_opportunity` returns one with its
full text and its requirements (M7.2), or raises `OpportunityNotFoundError` (also for a
posting that isn't visible). Posting texts are never translated: `language`
says which language each is in.

`requirements_of` returns a posting's requirements (saved by
app/services/opportunity_requirements.py): every system's, or one system's, grouped by
system, then skills, experience, qualifications, required before nice to have.
`requirements_by_posting` does the same for many postings in one query.
"""

import uuid
from collections import defaultdict
from collections.abc import Collection
from datetime import date

from pydantic import BaseModel, ConfigDict
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.db.values import Importance, RequirementKind, System
from app.opportunities.visibility import is_visible, visible


class OpportunityNotFoundError(Exception):
    pass


class OpportunitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    organization: str
    kind: str
    location: str | None
    language: str
    url: str | None
    posted_on: date | None


class RequirementView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: RequirementKind
    skill_id: str | None
    importance: Importance
    raw_text: str
    min_years: float | None
    produced_by: System


class OpportunityDetail(OpportunitySummary):
    description: str
    requirements: list[RequirementView]


def list_opportunities(session: Session) -> list[OpportunitySummary]:
    rows = session.scalars(
        select(Opportunity)
        .where(visible())
        .order_by(Opportunity.posted_on.desc().nulls_last(), Opportunity.title)
    )
    return [OpportunitySummary.model_validate(row) for row in rows]


def get_opportunity(session: Session, opportunity_id: uuid.UUID) -> OpportunityDetail:
    row = session.get(Opportunity, opportunity_id)
    if row is None or not is_visible(row):
        raise OpportunityNotFoundError
    summary = OpportunitySummary.model_validate(row)
    return OpportunityDetail(
        **summary.model_dump(),
        description=row.description,
        requirements=requirements_of(session, opportunity_id),
    )


def requirements_of(
    session: Session, opportunity_id: uuid.UUID, *, produced_by: System | None = None
) -> list[RequirementView]:
    _check_exists(session, opportunity_id)
    rows = requirements_by_posting(session, [opportunity_id])[opportunity_id]
    return [r for r in rows if produced_by in (None, r.produced_by)]


def requirements_by_posting(
    session: Session, opportunity_ids: Collection[uuid.UUID]
) -> defaultdict[uuid.UUID, list[RequirementView]]:
    """Posting id -> its requirements from every system; an empty list if it has none."""
    kinds = {"skill": 0, "experience": 1, "qualification": 2}
    order = case(kinds, value=OpportunityRequirement.kind)
    query = (
        select(OpportunityRequirement)
        .where(OpportunityRequirement.opportunity_id.in_(opportunity_ids))
        .order_by(
            OpportunityRequirement.produced_by,
            order,
            OpportunityRequirement.importance.desc(),  # "required" before "nice_to_have"
            OpportunityRequirement.skill_id,
            OpportunityRequirement.raw_text,
        )
    )
    out: defaultdict[uuid.UUID, list[RequirementView]] = defaultdict(list)
    for row in session.scalars(query):
        out[row.opportunity_id].append(RequirementView.model_validate(row))
    return out


def _check_exists(session: Session, opportunity_id: uuid.UUID) -> None:
    if session.get(Opportunity, opportunity_id) is None:
        raise OpportunityNotFoundError
