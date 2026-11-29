"""Saves and reads a posting's requirements (M7.2). Both extractors return a
`PostingRequirements` (app/opportunities/requirements.py): the rules (System A,
app/skills/posting_finder.py) and the Opportunity Agent (System C, app/agents/opportunity.py).

- `save_requirements(session, opportunity_id, requirements, produced_by=...)` replaces
  that system's rows for the posting with the new ones (one row per skill, experience
  or qualification item). The other system's rows stay: each system matches with its
  own set (M7.3, M7.5).

Reading them back is in app/services/opportunities.py (`requirements_of`, and the
posting detail). Raises `OpportunityNotFoundError` for an unknown posting. Like the
other services this flushes but never commits.
"""

import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.db.values import System
from app.opportunities.requirements import PostingRequirements
from app.services.opportunities import OpportunityNotFoundError


def save_requirements(
    session: Session,
    opportunity_id: uuid.UUID,
    requirements: PostingRequirements,
    *,
    produced_by: System,
) -> int:
    """Returns how many rows were saved."""
    _check_exists(session, opportunity_id)
    session.execute(
        delete(OpportunityRequirement).where(
            OpportunityRequirement.opportunity_id == opportunity_id,
            OpportunityRequirement.produced_by == produced_by,
        )
    )
    rows = [
        OpportunityRequirement(kind="skill", skill_id=s.skill_id, importance=s.importance,
                               raw_text=s.raw_text)
        for s in requirements.skills
    ] + [
        OpportunityRequirement(kind="experience", importance=e.importance, raw_text=e.raw_text,
                               min_years=e.min_years)
        for e in requirements.experience
    ] + [
        OpportunityRequirement(kind="qualification", importance=q.importance, raw_text=q.raw_text)
        for q in requirements.qualifications
    ]  # fmt: skip
    for row in rows:
        row.opportunity_id, row.produced_by = opportunity_id, produced_by
    session.add_all(rows)
    session.flush()
    return len(rows)


def _check_exists(session: Session, opportunity_id: uuid.UUID) -> None:
    if session.get(Opportunity, opportunity_id) is None:
        raise OpportunityNotFoundError
