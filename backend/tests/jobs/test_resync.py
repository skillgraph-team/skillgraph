"""The weekly re-sync (M12.6, D-044). Needs the test database. No network: GitHub answers
from the saved fake (tests/fixtures/github), and the agents' rebuild is a stand-in.
"""

import dataclasses
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db.models import Profile, ProfileChange, Source, User, UserSkill
from app.ingestion.safe_fetch import SafeFetcher
from app.jobs.resync import ResyncDeps, run
from app.services.github_consent import GITHUB_CONSENT_TEXT_DATE
from app.services.github_imports import give_consent, import_github, withdraw_consent
from app.services.repo_reading import repos_state
from app.services.skill_profile import build_profile
from app.services.source_fingerprint import sources_fingerprint
from app.skills.taxonomy import load_taxonomy
from tests.db.factories import make_profile, make_run, make_user
from tests.fixtures.github.fake_github import FakeGitHub

LANGUAGES = "/repos/test-student/shop-api/languages"


@pytest.fixture
def fake() -> FakeGitHub:
    return FakeGitHub()


@pytest.fixture
def started() -> list[uuid.UUID]:
    """The users the job started an agent run for."""
    return []


@pytest.fixture
def deps(fake: FakeGitHub, tmp_path: Path, started: list[uuid.UUID]) -> ResyncDeps:
    no_site = SafeFetcher(
        httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    )
    return ResyncDeps(
        github=fake.client(tmp_path, cache_seconds=0),
        fetcher=no_site,
        max_repos=20,
        start_agent_run=lambda user: started.append(user.id),
        sleep=lambda seconds: None,
    )


def student(session: Session, fake: FakeGitHub, deps: ResyncDeps, **profile: object) -> User:
    """A student with the fake GitHub account imported and a rules-built profile."""
    user = make_user(session)
    make_profile(session, user, **profile)
    give_consent(session, user)
    import_github(session, user, "test-student", client=deps.github, max_repos=20)
    build_profile(session, user)
    return user


def skills_of(session: Session, user: User) -> set[str]:
    return {s.skill_id for s in build_profile(session, user)}


@pytest.fixture(autouse=True)
def skill_list(db_session: Session) -> None:
    load_taxonomy(db_session)


def test_a_changed_repo_is_picked_up_on_the_next_run(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps
) -> None:
    user = student(db_session, fake, deps)
    assert "go" not in skills_of(db_session, user)

    fake.responses[LANGUAGES] = {"status": 200, "headers": {}, "body": {"Python": 9000, "Go": 6000}}
    report = run(db_session, deps)

    assert report.resynced == [user.id]
    history = db_session.scalars(
        select(ProfileChange).where(
            ProfileChange.user_id == user.id, ProfileChange.skill_id == "go"
        )
    ).all()
    assert [(h.change, h.cause) for h in history] == [("added", "resync")]  # M12.7
    assert "go" in skills_of(db_session, user)


def test_a_user_who_turned_it_off_is_skipped(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps
) -> None:
    student(db_session, fake, deps, resync_enabled=False)
    assert run(db_session, deps).resynced == []


def test_nothing_runs_without_consent(db_session: Session, deps: ResyncDeps) -> None:
    make_profile(db_session, make_user(db_session), github_username="test-student")
    assert run(db_session, deps).resynced == []


def test_a_failed_import_does_not_break_other_users(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps
) -> None:
    broken = student(db_session, fake, deps)
    fine = student(db_session, fake, deps)
    # The first user's username now fails on GitHub; the second one's still works.
    profile = db_session.scalars(select(Profile).where(Profile.user_id == broken.id)).one()
    profile.github_username = "nobody-here"
    db_session.flush()

    report = run(db_session, deps)
    assert report.resynced == [fine.id]
    assert report.failed == {broken.id: "github_user_not_found"}
    # The failed user's sources are untouched.
    assert db_session.scalars(select(Source).where(Source.user_id == broken.id)).first()


def test_an_agent_built_profile_gets_an_agent_run_within_the_weekly_cap(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps, started: list[uuid.UUID]
) -> None:
    users = [student(db_session, fake, deps) for _ in range(3)]
    db_session.execute(
        update(UserSkill)
        .where(UserSkill.user_id.in_([u.id for u in users]))
        .values(produced_by="multi_agent")
    )
    db_session.flush()

    report = run(db_session, deps, max_agent_runs=2)
    assert len(started) == 2
    assert len(report.waiting) == 1  # over the cap: next week, never the rules
    assert set(started) | set(report.waiting) == {u.id for u in users}
    assert set(report.resynced) == {u.id for u in users}  # every import still ran


def test_an_agent_run_that_fails_to_start_stops_nobody_else(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps, started: list[uuid.UUID]
) -> None:
    """Audit fix: one failed start used to end the whole job."""
    users = [student(db_session, fake, deps) for _ in range(2)]
    db_session.execute(
        update(UserSkill)
        .where(UserSkill.user_id.in_([u.id for u in users]))
        .values(produced_by="multi_agent")
    )
    db_session.flush()

    def start(user: User) -> None:
        if not started:
            started.append(user.id)
            raise RuntimeError("the account was just deleted")
        started.append(user.id)

    report = run(db_session, dataclasses.replace(deps, start_agent_run=start))
    assert len(started) == 2
    assert list(report.failed.values()) == ["agent_run_failed"]


def built_by_the_agents(session: Session, user: User) -> None:
    """The profile as a finished agent build of the user's sources leaves it."""
    session.execute(
        update(UserSkill).where(UserSkill.user_id == user.id).values(produced_by="multi_agent")
    )
    read = sources_fingerprint(session.scalars(select(Source).where(Source.user_id == user.id)))
    make_run(session, user, workflow="build_profile", status="succeeded",
             result={"sources_fingerprint": read})  # fmt: skip


def test_an_agent_built_profile_with_nothing_new_gets_no_agent_run(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps, started: list[uuid.UUID]
) -> None:
    user = student(db_session, fake, deps)
    built_by_the_agents(db_session, user)

    report = run(db_session, deps)
    assert started == []
    assert (report.resynced, report.unchanged) == ([user.id], [user.id])
    assert repos_state(db_session, user.id) == "read"  # still what the build read


def test_a_changed_repo_starts_the_agent_run_even_a_week_after_the_import(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps, started: list[uuid.UUID]
) -> None:
    """Over the cap in the week of the change, the user must still get the run next week,
    when the import itself finds nothing new."""
    user = student(db_session, fake, deps)
    built_by_the_agents(db_session, user)
    fake.responses[LANGUAGES] = {"status": 200, "headers": {}, "body": {"Python": 9000, "Go": 6000}}

    assert run(db_session, deps, max_agent_runs=0).waiting == [user.id]
    assert repos_state(db_session, user.id) == "not_read"
    assert started == []
    assert run(db_session, deps).unchanged == []
    assert started == [user.id]


def test_an_old_github_consent_is_skipped_quietly_and_the_portfolio_still_checked(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps
) -> None:
    """M18.4: the consent text changed. The user is only eligible for their portfolio."""
    user = student(db_session, fake, deps)
    profile = db_session.scalars(select(Profile).where(Profile.user_id == user.id)).one()
    profile.github_consent_at = GITHUB_CONSENT_TEXT_DATE - timedelta(seconds=1)
    profile.portfolio_consent_at = GITHUB_CONSENT_TEXT_DATE
    db_session.add(Source(user_id=user.id, kind="portfolio", title="site", details={}))
    db_session.flush()
    had, asked = skills_of(db_session, user), len(fake.requests)

    summary = run(db_session, deps)

    assert len(fake.requests) == asked
    assert skills_of(db_session, user) == had
    assert summary.failed == {}


@pytest.mark.parametrize("change", ["withdraws", "deletes the account"])
def test_a_user_who_leaves_while_the_job_runs_stops_nobody(
    db_session: Session, fake: FakeGitHub, deps: ResyncDeps, tmp_path: Path, change: str
) -> None:
    """The first user goes while GitHub answers about them; the last before their turn."""
    users = [student(db_session, fake, deps) for _ in range(3)]
    first, second, last = sorted(user.id for user in users)  # the job's order
    db_session.commit()
    real = deps.github.get
    done = []

    def get(path: str, params: dict[str, str | int] | None = None) -> object:
        if not done:
            done.append(path)
            for user_id in (first, last):
                user = db_session.get(User, user_id)
                assert user is not None
                if change == "withdraws":
                    withdraw_consent(db_session, user, cache_dir=tmp_path)
                else:
                    db_session.execute(delete(User).where(User.id == user_id))
        return real(path, params)

    deps.github.get = get  # type: ignore[method-assign]
    report = run(db_session, deps)

    assert report.failed == {} and second in report.resynced
    left = db_session.scalars(select(Source.user_id).where(Source.kind == "github_repo"))
    assert set(left) == {second}
