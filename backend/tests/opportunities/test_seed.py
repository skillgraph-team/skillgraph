"""Tests for loading the curated postings into the database (M7.1)."""

import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity
from app.opportunities.seed import SEED_FILE, load_seed, read_seed

POSTING = {
    "id": "o01",
    "source": "made_up",
    "title": "Backend Intern",
    "organization": "A start-up",
    "kind": "internship",
    "location": "Lyon",
    "language": "en",
    "url": None,
    "posted_on": "2026-11-02",
    "description": "Python, SQL.\n",
}


def write(tmp_path: Path, *postings: dict[str, object]) -> Path:
    path = tmp_path / "postings.json"
    path.write_text(json.dumps(list(postings)), encoding="utf-8")
    return path


def count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Opportunity)) or 0


def test_the_committed_seed_file_loads_every_posting(db_session: Session) -> None:
    postings = read_seed(SEED_FILE)
    counts = load_seed(db_session, postings)
    assert counts.added == len(postings) >= 25 and count(db_session) == len(postings)


def test_loading_twice_changes_nothing_and_keeps_ids(db_session: Session, tmp_path: Path) -> None:
    path = write(tmp_path, POSTING)
    load_seed(db_session, read_seed(path))
    first_id = db_session.scalars(select(Opportunity.id)).one()
    counts = load_seed(db_session, read_seed(path))
    assert (counts.added, counts.updated, counts.removed) == (0, 1, 0)
    assert db_session.scalars(select(Opportunity.id)).one() == first_id


def test_a_changed_posting_is_updated_and_a_dropped_one_removed(
    db_session: Session, tmp_path: Path
) -> None:
    other = POSTING | {"id": "o02", "title": "Data Intern"}
    load_seed(db_session, read_seed(write(tmp_path, POSTING, other)))
    changed = POSTING | {"description": "Python, SQL, Docker.\n"}
    counts = load_seed(db_session, read_seed(write(tmp_path, changed)))
    assert (counts.added, counts.updated, counts.removed) == (0, 1, 1)
    row = db_session.scalars(select(Opportunity)).one()
    assert row.description == "Python, SQL, Docker.\n"
