"""Posting importers (M13.4, D-022): Arbeitnow, on saved responses through a fake HTTP
transport, never the network. Needs the test database.

The saved pages hold four made-up jobs: a Python internship (English, remote), a senior
architect role (not for students), a German working-student role (not en/fr), and a
French web internship on page 2.
"""

import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityRequirement
from app.opportunities.importers.arbeitnow import BASE_URL, fetch_jobs, normalize
from app.opportunities.importers.base import import_postings
from app.services.find_internships_workflow import posting_candidates
from app.skills.taxonomy import load_taxonomy

PAGES = Path(__file__).resolve().parents[1] / "fixtures" / "arbeitnow"


def fake_client(pages: dict[int, dict]) -> httpx.Client:  # type: ignore[type-arg]
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        page = int(request.url.params.get("page", "1"))
        return httpx.Response(200, json=pages[page])

    client = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handle))
    client.seen = seen  # type: ignore[attr-defined]
    return client


def saved() -> dict[int, dict]:  # type: ignore[type-arg]
    return {n: json.loads((PAGES / f"page{n}.json").read_text(encoding="utf-8")) for n in (1, 2)}


def test_only_student_roles_in_english_or_french_are_kept() -> None:
    jobs = fetch_jobs(fake_client(saved()), max_pages=5, pause=lambda: None)
    kept = [p for p in (normalize(j) for j in jobs) if p is not None]
    assert [(p.title, p.kind, p.language) for p in kept] == [
        ("Backend Intern (Python)", "internship", "en"),
        ("Stage Développeur Web", "internship", "fr"),
    ]
    intern = kept[0]
    assert intern.description.startswith("We are looking for an intern who knows Python")
    assert "<" not in intern.description and "Docker & Git" in intern.description
    assert intern.location == "Berlin · Remote"
    assert intern.url.startswith("https://www.arbeitnow.com/jobs/")
    assert intern.external_id == "backend-intern-python-example-gmbh-1001"


def test_pages_are_followed_up_to_the_limit() -> None:
    client = fake_client(saved())
    assert len(fetch_jobs(client, max_pages=1, pause=lambda: None)) == 3
    assert len(fetch_jobs(client, max_pages=5, pause=lambda: None)) == 4


@pytest.fixture
def imported(db_session: Session) -> list[Opportunity]:
    load_taxonomy(db_session)
    jobs = fetch_jobs(fake_client(saved()), max_pages=5, pause=lambda: None)
    counts = import_postings(db_session, "arbeitnow", [p for p in map(normalize, jobs) if p])
    assert (counts.created, counts.updated) == (2, 0)
    return list(db_session.scalars(select(Opportunity).where(Opportunity.source == "arbeitnow")))


def test_imported_postings_keep_their_source_and_link_and_are_read(
    db_session: Session, imported: list[Opportunity]
) -> None:
    intern = next(p for p in imported if p.language == "en")
    assert (intern.source, intern.status, intern.organization) == (
        "arbeitnow",
        "approved",
        "Example GmbH",
    )
    assert intern.url and intern.posted_on is not None
    skills = set(
        db_session.scalars(
            select(OpportunityRequirement.skill_id).where(
                OpportunityRequirement.opportunity_id == intern.id
            )
        )
    )
    assert {"python", "postgresql"} <= skills


def test_imported_postings_show_up_in_matching(
    db_session: Session, imported: list[Opportunity]
) -> None:
    titles = {c.title for c in posting_candidates(db_session, "rules")}
    assert "Backend Intern (Python)" in titles


def test_importing_again_updates_instead_of_duplicating(
    db_session: Session, imported: list[Opportunity]
) -> None:
    pages = saved()
    pages[1]["data"][0]["description"] = (
        "<p>Now we also want Java and Python for this internship. You will build services "
        "with our backend team, write tests and review code, and learn how we ship to "
        "production every week with a mentor at your side.</p>"
    )
    jobs = fetch_jobs(fake_client(pages), max_pages=5, pause=lambda: None)
    counts = import_postings(db_session, "arbeitnow", [p for p in map(normalize, jobs) if p])
    assert (counts.created, counts.updated, counts.unchanged) == (0, 1, 1)
    rows = db_session.scalars(select(Opportunity).where(Opportunity.source == "arbeitnow")).all()
    assert len(rows) == 2
    intern = next(r for r in rows if r.language == "en")
    skills = set(
        db_session.scalars(
            select(OpportunityRequirement.skill_id).where(
                OpportunityRequirement.opportunity_id == intern.id
            )
        )
    )
    assert "java" in skills and "postgresql" not in skills
