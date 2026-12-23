"""Tests for saving the skills found in an imported repo as evidence records (M4.3).
Needs the test database. The repo is made up."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Evidence, Source
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.services.repo_evidence import NotARepoError, repo_findings
from app.services.skill_profile import build_profile, list_skills
from app.skills.code_finder import CODE_PIECES_PER_SKILL
from app.skills.index import SkillIndex
from app.skills.taxonomy import load_taxonomy
from tests.db.factories import make_profile, make_source, make_user

TODAY = date(2026, 11, 26)

DETAILS = {
    "owner": "sam",
    "html_url": "https://github.com/sam/shop-api",
    "description": None,
    "is_fork": False,
    "is_archived": False,
    "default_branch": "main",
    "pushed_at": "2026-11-01T09:00:00Z",
    "topics": [],
    "languages": {"Python": 9000, "Shell": 1000},
    "language_shares": {"Python": 90.0, "Shell": 10.0},
    "commits": {"by_user": 10, "total": 10},
    "readme": {"path": "README.md", "content": "Built with FastAPI.\n", "truncated": False},
    "dependency_files": [{"path": "requirements.txt", "content": "fastapi\n", "truncated": False}],
    "file_list_truncated": False,
}


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def repo_source(session: Session):  # type: ignore[no-untyped-def]
    user = make_user(session)
    return make_source(
        session,
        user,
        kind="github_repo",
        title="sam/shop-api",
        details=DETAILS,
        text="Built with FastAPI.\n",
        language="en",
    )


def save(session: Session, source: Source, index: SkillIndex) -> list[FoundEvidence]:
    findings = repo_findings(source, index, github_username="sam", today=TODAY)
    return replace_source_evidence(session, source, findings)


def test_each_finding_becomes_an_evidence_record(db_session: Session, index: SkillIndex) -> None:
    repo = repo_source(db_session)

    saved = save(db_session, repo, index)

    assert [(s.evidence.type, s.evidence.quote, s.skill_ids) for s in saved] == [
        ("repo_language", "Python 90%", ["python"]),
        ("repo_language", "Shell 10%", ["bash"]),
        ("repo_dependency", "fastapi", ["fastapi"]),
        ("repo_readme", "Built with FastAPI.", ["fastapi"]),
    ]
    assert saved[0].evidence.location["owned"] is True
    assert {s.evidence.source_id for s in saved} == {repo.id}


def test_running_again_replaces_the_old_records(db_session: Session, index: SkillIndex) -> None:
    repo = repo_source(db_session)
    save(db_session, repo, index)

    second = save(db_session, repo, index)

    stored = set(db_session.scalars(select(Evidence.id).where(Evidence.source_id == repo.id)))
    assert stored == {s.evidence.id for s in second}
    assert len(stored) == 4


def test_a_cv_source_is_refused(db_session: Session, index: SkillIndex) -> None:
    cv = make_source(db_session, make_user(db_session))
    with pytest.raises(NotARepoError):
        save(db_session, cv, index)


def test_code_files_become_evidence_up_to_the_limit_over_all_repos(db_session: Session) -> None:
    """M18.3: from the saved copy of the code to the skill's status, with eight repos."""
    load_taxonomy(db_session)
    user = make_user(db_session)
    make_profile(db_session, user, github_username="sam")
    routes = "from fastapi import APIRouter\n\nrouter = APIRouter()\n" + "".join(
        f'\n\n@router.get("/r{n}")\ndef r{n}():\n    return {n}\n' for n in range(3)
    )
    file = {"path": "api.py", "content": routes, "truncated": False, "language": "Python",
            "authored": True}  # fmt: skip
    for n in range(8):
        make_source(db_session, user, kind="github_repo", title=f"sam/r{n}",
                    details=DETAILS | {"code_files": [file], "dependency_files": [],
                                       "readme": None})  # fmt: skip
    build_profile(db_session, user, today=TODAY)

    fastapi = next(s for s in list_skills(db_session, user) if s.skill_id == "fastapi")
    assert (fastapi.status, fastapi.confidence) == ("demonstrated", "high")
    assert len(fastapi.evidence) == CODE_PIECES_PER_SKILL
    assert {(e.type, e.quote) for e in fastapi.evidence} == {("repo_code", '@router.get("/r0")')}
