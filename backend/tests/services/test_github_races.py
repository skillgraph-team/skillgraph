"""What happens when two requests of the same user overlap: one saves GitHub data while the
other takes it away (consent withdrawn, repo removed, account deleted). Nothing may stay
behind, in the database or in the cache of GitHub's answers, and nothing may crash.

These tests really commit, on connections of their own, and delete their user at the end.
The second request starts on another thread and must wait for the first one's commit.
"""

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Event, Thread
from typing import Any

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.db.models import Profile, Skill, Source, User, UserSkill
from app.ingestion.github_client import GitHubClient, GitHubError, GitHubUnavailableError
from app.services.accounts import delete_account
from app.services.added_repos import add_repo
from app.services.github_consent import GitHubConsentRequiredError
from app.services.github_imports import give_consent, import_github, withdraw_consent
from app.services.skill_profile import build_profile
from app.services.sources import delete_source
from app.skills.taxonomy import load_taxonomy
from tests.fixtures.github.fake_github import FakeGitHub

ME = "test-student"
PASSWORD = "a long enough password"
Action = Callable[[Session, User], object]


class World:
    """One user who agreed, a fake GitHub, and its cache folder."""

    def __init__(self, engine: Engine, user_id: uuid.UUID, cache: Path) -> None:
        self.engine, self.user_id, self.cache = engine, user_id, cache
        self.github = FakeGitHub()
        self.github.add_team_repo()
        self.client: GitHubClient = self.github.client(cache, cache_seconds=0)

    def do(self, action: Action) -> None:
        with Session(self.engine) as session:
            user = session.get(User, self.user_id)
            assert user is not None
            action(session, user)
            session.commit()

    def overlap(self, first: Action, second: Action) -> list[Exception]:
        """`second` starts when `first` has done everything but its commit."""
        errors: list[Exception] = []
        started = Event()

        def run_second() -> None:
            def action(session: Session, user: User) -> None:
                started.set()
                second(session, user)

            try:
                self.do(action)
            except Exception as error:
                errors.append(error)

        thread = Thread(target=run_second)
        with Session(self.engine) as session:
            user = session.get(User, self.user_id)
            assert user is not None
            first(session, user)
            thread.start()
            assert started.wait(5)
            thread.join(0.7)  # long enough to finish if nothing makes it wait
            session.commit()
        thread.join(20)
        assert not thread.is_alive()
        return errors

    def during_the_fetch(self, action: Action, *, then: Exception | None = None) -> None:
        """Runs `action` when GitHub is asked for the third time; `then` fails that request."""
        real, asked = self.client.get, 0

        def get(path: str, params: dict[str, str | int] | None = None) -> Any:
            nonlocal asked
            asked += 1
            if asked == 3:
                self.do(action)
                if then is not None:
                    raise then
            return real(path, params)

        self.client.get = get  # type: ignore[method-assign]

    # --- the requests ---

    def import_(self, session: Session, user: User) -> None:
        import_github(session, user, ME, client=self.client, max_repos=20)

    def add(self, session: Session, user: User) -> None:
        add_repo(session, user, "team/shop", client=self.client)

    def withdraw(self, session: Session, user: User) -> None:
        withdraw_consent(session, user, cache_dir=self.cache)

    def remove(self, title: str) -> Action:
        def action(session: Session, user: User) -> None:
            source = session.scalars(
                select(Source).where(Source.user_id == user.id, Source.title == title)
            ).one()
            folders = {"upload_dir": self.cache, "github_cache_dir": self.cache}
            delete_files = delete_source(session, user, source.id, **folders)
            session.commit()
            delete_files()

        return action

    def delete_user(self, session: Session, user: User) -> None:
        delete_files = delete_account(
            session,
            user,
            password=PASSWORD,
            upload_dir=self.cache / "uploads",
            github_cache_dir=self.cache,
        )
        session.commit()
        delete_files()

    # --- what is left ---

    def repos(self) -> list[str]:
        with Session(self.engine) as session:
            return sorted(
                session.scalars(select(Source.title).where(Source.user_id == self.user_id))
            )

    def username(self) -> str | None:
        with Session(self.engine) as session:
            query = select(Profile.github_username).where(Profile.user_id == self.user_id)
            return session.scalar(query)

    def cached(self, about: str = "") -> list[str]:
        texts = [path.read_text(encoding="utf-8") for path in self.cache.glob("*.json")]
        return [text[:80] for text in texts if about in text]


@pytest.fixture
def world(test_engine: Engine, tmp_path: Path) -> Iterator[World]:
    with Session(test_engine) as session:
        had_skills = session.scalar(select(Skill.id).limit(1)) is not None
        if not had_skills:
            load_taxonomy(session)
        user = User(
            email=f"{uuid.uuid4().hex}@example.com",
            password_hash=hash_password(PASSWORD),
            preferred_language="en",
        )
        session.add(user)
        session.flush()
        give_consent(session, user)
        session.commit()
        user_id = user.id
    yield World(test_engine, user_id, tmp_path / "cache")
    with Session(test_engine) as session:
        if user := session.get(User, user_id):
            session.delete(user)
            session.flush()
        if not had_skills:
            for skill in session.scalars(select(Skill)):
                session.delete(skill)
        session.commit()


def test_withdrawing_waits_for_a_first_import(world: World) -> None:
    assert world.overlap(world.import_, world.withdraw) == []

    assert (world.repos(), world.username(), world.cached()) == ([], None, [])


def test_withdrawing_waits_for_an_added_repo(world: World) -> None:
    world.do(world.import_)

    assert world.overlap(world.add, world.withdraw) == []

    assert (world.repos(), world.username(), world.cached()) == ([], None, [])


def test_deleting_the_account_waits_for_an_import(world: World) -> None:
    assert world.overlap(world.import_, world.delete_user) == []

    assert (world.repos(), world.cached()) == ([], [])


def test_removing_a_repo_during_an_import_of_it(world: World) -> None:
    world.do(world.import_)
    world.do(world.add)

    assert world.overlap(world.import_, world.remove("team/shop")) == []

    assert "team/shop" not in world.repos()
    assert world.cached("team/shop") == []


def test_an_import_during_the_removal_of_a_repo(world: World) -> None:
    world.do(world.import_)
    world.do(world.add)

    def remove(session: Session, user: User) -> None:
        source = session.scalars(select(Source).where(Source.title == "team/shop")).one()
        delete_source(
            session, user, source.id, upload_dir=world.cache, github_cache_dir=world.cache
        )

    assert world.overlap(remove, world.import_) == []
    assert "team/shop" not in world.repos()


def test_a_repo_removed_while_github_answers_does_not_come_back(world: World) -> None:
    world.do(world.import_)
    world.do(world.add)
    world.during_the_fetch(world.remove("team/shop"))

    world.do(world.import_)

    assert "team/shop" not in world.repos()
    assert world.cached("team/shop") == []


@pytest.mark.parametrize("removal", ["withdraw", "remove"])
def test_a_rules_build_during_a_removal(world: World, removal: str) -> None:
    world.do(world.import_)
    title = f"{ME}/shop-api"

    def take_away(session: Session, user: User) -> None:
        if removal == "withdraw":
            world.withdraw(session, user)
        else:
            source = session.scalars(
                select(Source).where(Source.user_id == user.id, Source.title == title)
            ).one()
            delete_source(
                session, user, source.id, upload_dir=world.cache, github_cache_dir=world.cache
            )

    assert world.overlap(take_away, build_profile) == []
    assert title not in world.repos()


def test_a_withdrawal_during_a_rules_build(world: World) -> None:
    world.do(world.import_)

    assert world.overlap(build_profile, world.withdraw) == []

    with Session(world.engine) as session:
        skills = session.scalars(select(UserSkill).where(UserSkill.user_id == world.user_id))
        assert skills.all() == []


@pytest.mark.parametrize("how", ["withdraw", "delete_user"])
@pytest.mark.parametrize("request_", ["import_", "add"])
@pytest.mark.parametrize("fails", [False, True])
def test_a_refused_import_leaves_nothing_in_the_cache(
    world: World, request_: str, how: str, fails: bool
) -> None:
    if request_ == "add":
        world.do(world.import_)
    error = GitHubUnavailableError() if fails else None
    world.during_the_fetch(getattr(world, how), then=error)

    with pytest.raises(GitHubError if fails else GitHubConsentRequiredError):
        world.do(getattr(world, request_))

    assert (world.repos(), world.cached()) == ([], [])


@pytest.mark.parametrize("known", [False, True])
def test_a_failed_import_keeps_the_cache_only_of_a_saved_username(
    world: World, known: bool
) -> None:
    """A withdrawal deletes what belongs to the saved username, and can't know another."""
    if known:
        world.do(world.import_)
    world.during_the_fetch(lambda session, user: None, then=GitHubUnavailableError())

    with pytest.raises(GitHubUnavailableError):
        world.do(world.import_)

    assert bool(world.cached()) == known
