"""Reads the curated postings (M7.1). They are loaded by app/opportunities/seed.py.

`list_opportunities` returns every posting without its text, newest first (then by
title); `get_opportunity` returns one with its full text, or raises
`OpportunityNotFoundError`. Posting texts are never translated: `language` says which
language each is in.
"""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Opportunity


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


class OpportunityDetail(OpportunitySummary):
    description: str


def list_opportunities(session: Session) -> list[OpportunitySummary]:
    rows = session.scalars(
        select(Opportunity).order_by(Opportunity.posted_on.desc().nulls_last(), Opportunity.title)
    )
    return [OpportunitySummary.model_validate(row) for row in rows]


def get_opportunity(session: Session, opportunity_id: uuid.UUID) -> OpportunityDetail:
    row = session.get(Opportunity, opportunity_id)
    if row is None:
        raise OpportunityNotFoundError
    return OpportunityDetail.model_validate(row)
