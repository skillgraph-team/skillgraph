"""Only approved, open postings reach students and matching (M13.3). Needs the test database.

One posting of each kind is made, each with a requirement: approved (open), approved but
closed (`closes_on` passed, shown as expired), pending, rejected, withdrawn. Every place
that reads postings for students or matching must see only the open approved one.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Match, Opportunity
from app.opportunities.extract import extract_with_rules
from app.opportunities.visibility import display_status
from app.services.find_internships_workflow import posting_candidates
from app.services.matches import match_all_with_rules, posting_for_matching
from app.services.opportunities import (
    OpportunityNotFoundError,
    get_opportunity,
    list_opportunities,
)
from app.services.opportunity_search import SearchFilters, search_opportunities
from app.skills.index import load_index
from tests.db.factories import make_opportunity, make_requirement, make_skill, make_user

YESTERDAY = date.today() - timedelta(days=1)


@pytest.fixture
def postings(db_session: Session) -> dict[str, Opportunity]:
    skill = make_skill(db_session)
    made = {
        "open": make_opportunity(db_session, title="Open"),
        "expired": make_opportunity(db_session, title="Expired", closes_on=YESTERDAY),
        "pending": make_opportunity(db_session, title="Pending", status="pending"),
        "rejected": make_opportunity(
            db_session, title="Rejected", status="rejected", rejection_reason="spam"
        ),
        "withdrawn": make_opportunity(db_session, title="Withdrawn", status="withdrawn"),
    }
    for posting in made.values():
        make_requirement(db_session, posting, skill_id=skill.id, produced_by="rules")
    return made


def test_curated_postings_are_approved_by_default(db_session: Session) -> None:
    posting = make_opportunity(db_session)
    db_session.refresh(posting)
    assert posting.status == "approved"


def test_display_status_shows_closed_approved_postings_as_expired(
    postings: dict[str, Opportunity],
) -> None:
    assert {name: display_status(p) for name, p in postings.items()} == {
        "open": "approved",
        "expired": "expired",
        "pending": "pending",
        "rejected": "rejected",
        "withdrawn": "withdrawn",
    }


def test_students_list_and_open_only_the_open_posting(
    db_session: Session, postings: dict[str, Opportunity]
) -> None:
    assert [p.title for p in list_opportunities(db_session)] == ["Open"]
    for name in ("expired", "pending", "rejected", "withdrawn"):
        with pytest.raises(OpportunityNotFoundError):
            get_opportunity(db_session, postings[name].id)


def test_search_finds_only_the_open_posting(
    db_session: Session, postings: dict[str, Opportunity]
) -> None:
    result = search_opportunities(
        db_session, make_user(db_session), SearchFilters(), page=1, page_size=50
    )
    assert [item.title for item in result.items] == ["Open"]


def test_matching_reads_only_the_open_posting(
    db_session: Session, postings: dict[str, Opportunity]
) -> None:
    assert [c.title for c in posting_candidates(db_session, "rules")] == ["Open"]
    assert [c.title for c in posting_candidates(db_session, "multi_agent")] == ["Open"]
    for name in ("expired", "pending", "rejected", "withdrawn"):
        with pytest.raises(OpportunityNotFoundError):
            posting_for_matching(db_session, postings[name].id, "rules")


def test_rules_matching_saves_matches_only_for_the_open_posting(
    db_session: Session, postings: dict[str, Opportunity]
) -> None:
    user = make_user(db_session)
    match_all_with_rules(db_session, user)
    matched = set(db_session.scalars(select(Match.opportunity_id).where(Match.user_id == user.id)))
    assert matched == {postings["open"].id}


def test_extraction_reads_only_approved_postings(
    db_session: Session, postings: dict[str, Opportunity]
) -> None:
    counts = extract_with_rules(db_session, load_index(db_session))
    assert counts.postings == 2  # open and expired: approved; expiry is only a display
