"""Duplicates, expiry and quality (M13.5). Needs the test database; the importer runs on
the saved Arbeitnow pages (test_importers.py), never the network.

- An imported posting with the same employer, title and nearly the same text as one
  already here is merged (not added), whatever the source.
- Imported postings have an unknown expiry: open 30 days after last seen; seeing them
  again extends it, so a posting gone from the source closes by itself.
- A posting too short or naming no skill isn't imported.
- A student matched to a posting that closed sees the match labeled closed, no link.
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, User
from app.opportunities.importers.arbeitnow import fetch_jobs, normalize
from app.opportunities.importers.base import UNKNOWN_EXPIRY_DAYS, import_postings
from app.services.opportunities import list_opportunities
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import sign_up
from tests.db.factories import make_match, make_opportunity
from tests.opportunities.test_importers import fake_client, saved


def imported(session: Session, pages=None, today=None):  # type: ignore[no-untyped-def]
    jobs = fetch_jobs(fake_client(pages or saved()), max_pages=5, pause=lambda: None)
    return import_postings(
        session, "arbeitnow", [p for p in map(normalize, jobs) if p], today=today
    )


def test_a_duplicate_from_another_source_is_merged(db_session: Session) -> None:
    load_taxonomy(db_session)
    make_opportunity(
        db_session,
        title="BACKEND INTERN (PYTHON)",
        organization="Example GmbH",
        description="We are looking for an intern who knows Python and PostgreSQL.\n"
        "You will work with Docker & Git in our team, build small services for our "
        "booking platform and write tests with a mentor who reviews your code every day.",
    )
    counts = imported(db_session)
    assert (counts.created, counts.duplicates) == (1, 1)
    titles = [o.title for o in db_session.scalars(select(Opportunity))]
    assert titles.count("Backend Intern (Python)") == 0


def test_unknown_expiry_closes_a_posting_no_longer_seen(db_session: Session) -> None:
    load_taxonomy(db_session)
    start = date.today()
    imported(db_session, today=start)
    row = db_session.scalars(select(Opportunity).where(Opportunity.language == "en")).one()
    assert row.closes_on == start + timedelta(days=UNKNOWN_EXPIRY_DAYS)

    later = start + timedelta(days=20)
    imported(db_session, today=later)  # still listed: open longer
    assert row.closes_on == later + timedelta(days=UNKNOWN_EXPIRY_DAYS)

    row.closes_on = date.today() - timedelta(days=1)  # no longer listed, its date passed
    db_session.flush()
    assert "Backend Intern (Python)" not in [p.title for p in list_opportunities(db_session)]


def test_incomplete_postings_are_not_imported(db_session: Session) -> None:
    load_taxonomy(db_session)
    pages = saved()
    pages[1]["data"][0]["description"] = "<p>Internship in our team. Apply now!</p>"
    counts = imported(db_session, pages)
    assert counts.incomplete == 1 and counts.created == 1


def test_a_match_with_a_closed_posting_is_labeled(client: TestClient, db_session: Session) -> None:
    sign_up(client, "me@example.com")
    user = db_session.scalars(select(User).where(User.email == "me@example.com")).one()
    open_posting = make_opportunity(db_session, title="Open one", url="https://example.com/1")
    closed = make_opportunity(
        db_session, title="Closed one", url="https://example.com/2",
        closes_on=date.today() - timedelta(days=1),
    )  # fmt: skip
    make_match(db_session, user, open_posting, category="strong", details={"skills": []})
    make_match(db_session, user, closed, category="partial", details={"skills": []})
    listed = {m["opportunity"]["title"]: m for m in client.get("/matches").json()}
    assert listed["Open one"]["posting_closed"] is False
    assert listed["Open one"]["opportunity"]["url"] == "https://example.com/1"
    assert listed["Closed one"]["posting_closed"] is True
    assert listed["Closed one"]["opportunity"]["url"] is None
    detail = client.get(f"/matches/{closed.id}")
    assert detail.status_code == 200 and detail.json()["posting_closed"] is True
