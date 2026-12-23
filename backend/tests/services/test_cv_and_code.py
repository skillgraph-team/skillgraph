"""The CV compared with the code, on saved skills and matches (M18.5, D-048): `code_check`
on each skill, `self_described` on each skill, and `self_described_only` on each match and in
the report, all worked out when read.
Needs the test database; no network. All data is made up."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, Skill, User, UserSkill, UserSkillEvidence
from app.services.matches import get_match, list_matches
from app.services.profile_save import save_profile
from app.services.repo_reading import mark_read, repos_state
from app.services.report import latest_report
from app.services.skill_profile import build_profile, list_skills, update_skill
from app.services.source_fingerprint import READ_MARK, sources_fingerprint
from app.skills.taxonomy import load_taxonomy
from tests.db import factories as f
from tests.services.test_self_test_evidence import make_quiz, take_quiz


@pytest.fixture
def user(db_session: Session) -> User:
    return f.make_user(db_session)


def give(
    session: Session, user: User, skill_id: str, types: list[str], category: str = "framework"
) -> list[UserSkillEvidence]:
    """A skill of the user with one supporting link per evidence type."""
    skill = f.make_skill(session, id=skill_id, category=category)
    row = f.make_user_skill(session, user, skill)
    links = []
    for type_ in types:
        kind = "github_repo" if type_.startswith("repo_") else "cv"
        details = {READ_MARK: True} if kind == "github_repo" else {}
        source = f.make_source(session, user, kind=kind, details=details)
        evidence = f.make_evidence(session, user, source, type=type_)
        links.append(f.make_link(session, row, evidence))
    return links


def checks(session: Session, user: User) -> dict[str, str | None]:
    return {s.skill_id: s.code_check for s in list_skills(session, user)}


def make_match(session: Session, user: User, skill_ids: list[str], **details: Any) -> Opportunity:
    posting = f.make_opportunity(session)
    skills = [
        {"skill_id": s, "importance": "required", "group": "matched", **details} for s in skill_ids
    ]
    f.make_match(session, user, posting, category="strong", score=0.9, details={"skills": skills})
    return posting


def test_each_skill_says_how_the_cv_and_the_code_compare(db_session: Session, user: User) -> None:
    give(db_session, user, "fastapi", ["cv_skills_list", "repo_code"])
    give(db_session, user, "react", ["cv_skills_list"])
    give(db_session, user, "docker", ["repo_code"])
    give(db_session, user, "teamwork", ["cv_skills_list"], category="soft")
    assert checks(db_session, user) == {
        "fastapi": "backed_by_code",
        "react": "cv_only",
        "docker": "code_only",
        "teamwork": "not_checkable",
    }
    react = next(s for s in list_skills(db_session, user) if s.skill_id == "react")
    assert update_skill(db_session, user, react.id, disputed=True).code_check == "cv_only"


def test_without_an_imported_repo_there_is_nothing_to_compare(
    db_session: Session, user: User
) -> None:
    give(db_session, user, "react", ["cv_skills_list"])
    f.make_source(db_session, f.make_user(db_session), kind="github_repo")  # someone else's
    assert checks(db_session, user) == {"react": None}
    assert {s.repos for s in list_skills(db_session, user)} == {"none"}
    # Imported, but no build has read it yet; a second repo that was read changes nothing.
    repo = f.make_source(db_session, user, kind="github_repo")
    f.make_source(db_session, user, kind="github_repo", details={READ_MARK: True})
    assert {s.repos for s in list_skills(db_session, user)} == {"not_read"}
    assert checks(db_session, user) == {"react": None}
    mark_read(repo)
    db_session.flush()
    assert {s.repos for s in list_skills(db_session, user)} == {"read"}
    assert checks(db_session, user) == {"react": "cv_only"}


def test_a_skill_says_when_only_the_student_describes_it(db_session: Session, user: User) -> None:
    """D-050, D-051: on the CV or typed in the app, whatever was imported and whatever the
    category; the status doesn't move."""
    give(db_session, user, "react", ["cv_project"])
    give(db_session, user, "teamwork", ["cv_experience"], category="soft")
    before = {s.skill_id: (s.status, s.confidence) for s in list_skills(db_session, user)}
    only = {s.skill_id: s.self_described for s in list_skills(db_session, user)}
    assert only == {"react": True, "teamwork": True}

    give(db_session, user, "fastapi", ["cv_project", "repo_code"])
    give(db_session, user, "docker", ["manual_project"])
    skills = {s.skill_id: s for s in list_skills(db_session, user)}
    only = {id_: s.self_described for id_, s in skills.items()}
    assert only == {"react": True, "teamwork": True, "fastapi": False, "docker": True}
    assert before == {id_: (skills[id_].status, skills[id_].confidence) for id_ in before}
    react = update_skill(db_session, user, skills["react"].id, note="mine")
    assert react.self_described is True


REPO = {
    "owner": "sam",
    "html_url": "https://github.com/sam/shop",
    "description": None,
    "is_fork": False,
    "is_archived": False,
    "default_branch": "main",
    "pushed_at": "2026-11-01T09:00:00Z",
    "topics": [],
    "languages": {},
    "language_shares": {},
}
"""A repo with nothing in it to find."""


def test_only_a_build_reads_the_repos_and_an_import_makes_them_unread(
    db_session: Session, user: User
) -> None:
    load_taxonomy(db_session)
    f.make_profile(db_session, user, github_username="sam")
    f.make_source(db_session, user, text="Skills: Python, Docker", language="en")
    build_profile(db_session, user)
    repo = f.make_source(db_session, user, kind="github_repo", title="sam/shop", details=REPO)
    assert checks(db_session, user)["python"] is None

    # Agent-built: a self-test touches only its own skill, so it isn't a rebuild.
    for row in db_session.scalars(select(UserSkill).where(UserSkill.user_id == user.id)):
        row.produced_by = "multi_agent"
    db_session.flush()
    take_quiz(db_session, user, make_quiz(db_session, "git"), right=6)
    assert {s.repos for s in list_skills(db_session, user)} == {"not_read"}

    before = sources_fingerprint([repo])
    build_profile(db_session, user)  # finds nothing in the repo, but has read it
    assert checks(db_session, user)["python"] == "cv_only"
    assert sources_fingerprint([repo]) == before  # the mark isn't content

    repo.details = dict(REPO)  # as importing it again does
    db_session.flush()
    assert checks(db_session, user)["python"] is None


def test_a_repo_imported_again_during_a_run_stays_unread(db_session: Session, user: User) -> None:
    repo = f.make_source(db_session, user, kind="github_repo", details=REPO)
    read_as = {repo.id: sources_fingerprint([repo])}
    repo.details = {**REPO, "topics": ["new"]}
    save_profile(db_session, user, source_ids=[repo.id], drafts=[], judged={}, read_as=read_as)
    assert repos_state(db_session, user.id) == "not_read"
    read_as = {repo.id: sources_fingerprint([repo])}
    save_profile(db_session, user, source_ids=[repo.id], drafts=[], judged={}, read_as=read_as)
    assert repos_state(db_session, user.id) == "read"


def test_the_students_own_website_doesnt_end_the_label(db_session: Session, user: User) -> None:
    [listed] = give(db_session, user, "postgresql", ["cv_skills_list"])
    posting = make_match(db_session, user, ["postgresql"])
    source = f.make_source(db_session, user)
    evidence = f.make_evidence(db_session, user, source, type="portfolio_project")
    f.make_link(db_session, db_session.get_one(UserSkill, listed.user_skill_id), evidence)
    assert get_match(db_session, user, posting.id).self_described_only is True


@pytest.mark.parametrize(
    ("type_", "location"),
    [
        ("repo_code", {}),
        ("repo_language", {}),
        ("certificate", {"field": "title", "line": 1, "link_status": "none"}),  # uploaded
        ("certificate", {"field": "title", "line": 1, "link_status": "checked"}),
        ("self_test", {}),
        ("assessment", {"confirmed": True}),
    ],
)
@pytest.mark.parametrize("via", [None, "postgresql"])
def test_any_support_besides_the_students_words_ends_the_label(
    db_session: Session, user: User, type_: str, location: dict[str, Any], via: str | None
) -> None:
    [listed] = give(db_session, user, "postgresql", ["cv_skills_list"])
    asked = "databases" if via else "postgresql"
    posting = make_match(db_session, user, [asked], via=via)
    assert get_match(db_session, user, posting.id).self_described_only is True

    source = f.make_source(db_session, user)
    evidence = f.make_evidence(db_session, user, source, type=type_, location=location)
    row = db_session.get_one(UserSkill, listed.user_skill_id)
    link = f.make_link(db_session, row, evidence)
    assert get_match(db_session, user, posting.id).self_described_only is False
    link.judgement = "weak"  # a weak hint isn't support
    db_session.flush()
    assert get_match(db_session, user, posting.id).self_described_only is True


@pytest.mark.parametrize(
    ("type_", "location"),
    [("manual_project", {}), ("cv_experience", {"typed": True}), ("user_added", {})],
)
def test_typing_it_in_the_app_doesnt_end_the_label(
    db_session: Session, user: User, type_: str, location: dict[str, Any]
) -> None:
    """D-051: the skill's label and the match's follow the same rule."""
    [listed] = give(db_session, user, "postgresql", ["cv_skills_list"])
    posting = make_match(db_session, user, ["postgresql"])
    evidence = f.make_evidence(
        db_session, user, f.make_source(db_session, user), type=type_, location=location
    )
    f.make_link(db_session, db_session.get_one(UserSkill, listed.user_skill_id), evidence)
    [skill] = list_skills(db_session, user)
    assert skill.self_described is True
    match = get_match(db_session, user, posting.id)
    assert (match.self_described_only, match.category, match.score) == (True, "strong", 0.9)


@pytest.mark.parametrize("kind", ["cv", "linkedin_pdf"])
def test_a_certification_line_on_the_cv_is_still_the_cv(
    db_session: Session, user: User, kind: str
) -> None:
    """Built by the real finders: the CV's line, then the same certificate uploaded."""
    load_taxonomy(db_session)
    text = "Skills\nDocker\n\nCertifications\nPython for Data Science, Coursera, 2025"
    f.make_source(db_session, user, kind=kind, text=text, language="en")
    build_profile(db_session, user)
    [python] = [s for s in list_skills(db_session, user) if s.skill_id == "python"]
    assert [e.type for e in python.evidence] == ["certificate"]
    posting = make_match(db_session, user, ["python"])
    assert get_match(db_session, user, posting.id).self_described_only is True

    f.make_source(
        db_session,
        user,
        kind="certificate",
        title="Python for Data Science",
        details={"link_status": "none"},
    )
    build_profile(db_session, user)
    assert get_match(db_session, user, posting.id).self_described_only is False


def test_a_match_is_self_described_only_until_code_backs_a_skill_it_matches(
    db_session: Session, user: User
) -> None:
    [_, code] = give(db_session, user, "fastapi", ["cv_skills_list", "repo_code"])
    give(db_session, user, "react", ["cv_skills_list"])
    backed = make_match(db_session, user, ["fastapi", "react"])
    listed = make_match(db_session, user, ["react"])

    found = {m.opportunity.id: m.self_described_only for m in list_matches(db_session, user)}
    assert found == {backed.id: False, listed.id: True}
    assert get_match(db_session, user, listed.id).self_described_only is True

    # Worked out from today's evidence: the same saved match changes, its score doesn't.
    code.judgement = "weak"
    db_session.flush()
    now = get_match(db_session, user, backed.id)
    assert (now.self_described_only, now.category, now.score) == (True, "strong", 0.9)


def test_someone_elses_code_never_backs_a_match(db_session: Session, user: User) -> None:
    other = f.make_user(db_session)
    [code] = give(db_session, other, "fastapi", ["repo_code"])
    skill = db_session.get_one(Skill, db_session.get_one(UserSkill, code.user_skill_id).skill_id)
    evidence = f.make_evidence(db_session, user, f.make_source(db_session, user))
    f.make_link(db_session, f.make_user_skill(db_session, user, skill), evidence)
    posting = make_match(db_session, user, ["fastapi"])
    assert get_match(db_session, user, posting.id).self_described_only is True


def test_the_report_says_which_matches_rest_on_the_students_words_only(
    db_session: Session, user: User
) -> None:
    give(db_session, user, "fastapi", ["repo_code"])
    give(db_session, user, "react", ["cv_skills_list"])
    backed = make_match(db_session, user, ["fastapi"])
    listed = make_match(db_session, user, ["react"])
    unsaved = f.make_opportunity(db_session)  # its match is gone
    postings = [backed, listed, unsaved]
    f.make_run(
        db_session,
        user,
        workflow="find_internships",
        status="succeeded",
        finished_at=datetime.now(UTC),
        result={
            "language": "en",
            "postings_considered": 3,
            "read_by_agent": [],
            "matches": [
                {
                    "opportunity_id": str(posting.id),
                    "title": posting.title,
                    "category": "partial",
                    "score": 0.5,
                    "requirements_by": "rules",
                    "explained_by": "rules",
                    "headline": None,
                    "gaps": [],
                    "recommendations": [],
                    "advised_by": None,
                }
                for posting in postings
            ],
        },
    )
    report = latest_report(db_session, user).report
    assert report is not None
    assert [m.self_described_only for m in report.matches] == [False, True, False]


def test_more_skills_and_matches_need_no_more_queries(db_session: Session, user: User) -> None:
    def statements() -> int:
        count = 0

        def record(*args: Any) -> None:
            nonlocal count
            count += 1

        connection = db_session.connection()
        event.listen(connection, "before_cursor_execute", record)
        try:
            list_skills(db_session, user)
            list_matches(db_session, user)
        finally:
            event.remove(connection, "before_cursor_execute", record)
        return count

    give(db_session, user, "fastapi", ["cv_skills_list", "repo_code"])
    make_match(db_session, user, ["fastapi"])
    first = statements()
    for n in range(4):
        give(db_session, user, f"skill{n}", ["cv_skills_list", "repo_code"])
        make_match(db_session, user, [f"skill{n}"])
    assert statements() == first
