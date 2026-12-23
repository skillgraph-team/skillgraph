"""Tests for the repos a user adds by name (M18.4): `POST /sources/github/repo`, what a new
import and the weekly re-sync do with them, removing one, and the repo facts of
`GET /sources`. GitHub is the saved fake, with the made-up team repo `team/shop`."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.github import get_github_client
from app.config import get_settings
from app.db.models import Source, User
from app.ingestion.safe_fetch import SafeFetcher
from app.main import app
from app.services import added_repos, github_imports
from app.services.added_repos import MAX_ADDED_REPOS
from app.services.resync import ResyncFailedError, Sources, resync_user
from tests.api.test_github import LISTING, give_consent, import_github
from tests.api.test_profile import error_code, sign_up
from tests.fixtures.github.fake_github import FakeGitHub, team_repo
from tests.ingestion.test_repo_code import MATE, ME, Account

SEARCH = "/repos/team/shop/commits?author=test-student&per_page=100"


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    return tmp_path / "cache"


@pytest.fixture
def fake(cache: Path) -> Iterator[FakeGitHub]:
    fake = FakeGitHub()
    fake.add_team_repo()
    settings = get_settings().model_copy(update={"github_max_repos": 20, "github_cache_dir": cache})
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_github_client] = lambda: fake.client(cache, cache_seconds=0)
    try:
        yield fake
    finally:
        app.dependency_overrides.pop(get_settings, None)
        app.dependency_overrides.pop(get_github_client, None)


@pytest.fixture
def student(client: TestClient, fake: FakeGitHub) -> TestClient:
    """Consented and imported: 4 repos of their own."""
    sign_up(client, "team@example.com")
    give_consent(client)
    assert import_github(client).status_code == 200
    fake.requests.clear()
    return client


def add(client: TestClient, repo: str = "team/shop"):  # type: ignore[no-untyped-def]
    return client.post("/sources/github/repo", json={"repo": repo})


def titles(client: TestClient) -> set[str]:
    return {source["title"] for source in client.get("/sources").json()}


def facts(client: TestClient, title: str = "team/shop") -> dict[str, Any]:
    [source] = [s for s in client.get("/sources").json() if s["title"] == title]
    found: dict[str, Any] = source["repo"]
    return found


def row(session: Session, title: str = "team/shop") -> Source:
    session.expire_all()
    return session.scalars(select(Source).where(Source.title == title)).one()


def test_adding_a_team_repo_answers_with_its_facts_only(student: TestClient) -> None:
    response = add(student, "https://github.com/team/shop/tree/main")

    assert response.status_code == 200, response.text
    source = response.json()
    assert set(source) == {
        "id", "kind", "title", "language", "url", "link_status", "repo", "created_at"
    }  # fmt: skip
    assert (source["kind"], source["title"]) == ("github_repo", "team/shop")
    assert source["url"] == "https://github.com/team/shop"
    assert source["repo"] == facts(student) == {
        "added_by_user": True,
        "owned": False,
        "is_fork": False,
        "commits": {"by_user": 10, "total": 40},  # the bot's 60 aren't counted
        "code_files": 2,
        "code_files_by_user": 1,
        "ai_credit": {"commits_checked": 1, "commits_credited": 1, "tools": ["Cursor"]},
    }  # fmt: skip


def test_facts_of_the_users_own_repos(student: TestClient, db_session: Session) -> None:
    shop, fork = (
        facts(student, "test-student/shop-api"),
        facts(student, "test-student/awesome-dashboard"),
    )

    assert shop["owned"] and not shop["added_by_user"]
    assert (shop["code_files"], shop["code_files_by_user"]) == (3, 2)
    assert fork["is_fork"] and fork["commits"] is None and fork["ai_credit"] is None
    # Imported before M18.2: we don't know, which isn't the same as none.
    old = row(db_session, "test-student/shop-api")
    old.details = {k: v for k, v in old.details.items() if k not in ("code_files", "ai_credit")}
    db_session.commit()
    assert facts(student, "test-student/shop-api")["code_files"] is None


def test_the_import_no_longer_sends_file_texts(student: TestClient) -> None:
    assert "from fastapi" not in import_github(student).text


@pytest.mark.parametrize(
    "repo",
    ["../x", "a/b/../..", "a@b/c", "team%2Fshop", "https://evil.example/a/b", "a" * 9_999],
)
def test_hostile_names_are_refused_before_asking_github(
    student: TestClient, fake: FakeGitHub, repo: str
) -> None:
    response = add(student, repo)

    assert response.status_code == 422
    assert error_code(response) == "github_repo_name_invalid"
    assert fake.requests == []


def test_login_consent_and_username_come_first(client: TestClient, fake: FakeGitHub) -> None:
    assert add(client).status_code == 401
    sign_up(client, "early@example.com")
    refused = add(client)
    assert (refused.status_code, error_code(refused)) == (403, "github_consent_required")
    give_consent(client)
    refused = add(client)
    assert (refused.status_code, error_code(refused)) == (409, "github_username_required")
    assert fake.requests == []


@pytest.mark.parametrize(
    ("status", "headers", "answer", "code"),
    [
        (404, {}, 404, "github_repo_not_found"),
        (503, {}, 502, "github_unavailable"),
        (403, {"x-ratelimit-remaining": "0"}, 429, "github_rate_limited"),
    ],
)
def test_github_errors(
    student: TestClient, fake: FakeGitHub, status: int, headers: Any, answer: int, code: str
) -> None:
    fake.override("/repos/team/shop", status, headers)
    response = add(student)

    assert (response.status_code, error_code(response)) == (answer, code)
    assert "team/shop" not in titles(student)


def test_forks_and_repos_without_the_users_commits(student: TestClient, fake: FakeGitHub) -> None:
    fake.answer(SEARCH, [])
    response = add(student)
    assert (response.status_code, error_code(response)) == (422, "github_repo_no_commits")
    fake.answer("/repos/team/shop", team_repo("team/shop", fork=True))
    response = add(student)
    assert (response.status_code, error_code(response)) == (422, "github_repo_is_fork")


def test_adding_again_refreshes_the_same_row(
    student: TestClient, fake: FakeGitHub, db_session: Session
) -> None:
    first = add(student).json()["id"]
    fake.answer("/repos/team/shop/languages", {"Go": 5})
    fake.answer("/repos/TEAM/Shop", team_repo("team/shop"))  # GitHub ignores the case

    assert add(student, "TEAM/Shop.git").json()["id"] == first
    assert row(db_session).details["languages"] == {"Go": 5}


def test_limit_on_added_repos(student: TestClient, fake: FakeGitHub) -> None:
    for number in range(MAX_ADDED_REPOS):
        fake.add_team_repo(f"team/r{number}")
        assert add(student, f"team/r{number}").status_code == 200
    fake.requests.clear()

    response = add(student)
    assert (response.status_code, error_code(response)) == (409, "github_repo_limit_reached")
    assert fake.requests == []
    assert add(student, "team/r0").status_code == 200  # refreshing one is fine


def test_a_new_import_refreshes_added_repos(
    student: TestClient, fake: FakeGitHub, db_session: Session
) -> None:
    source_id = add(student).json()["id"]
    fake.answer("/repos/team/shop/languages", {"Go": 5})

    response = import_github(student)

    assert response.json()[-1]["title"] == "team/shop" and len(response.json()) == 5
    source = row(db_session)
    assert str(source.id) == source_id
    assert source.details["languages"] == {"Go": 5} and source.details["added_by_user"]


@pytest.mark.parametrize("headers", [{}, {"x-ratelimit-remaining": "0"}])
def test_an_added_repo_that_cannot_be_read_now_keeps_its_data(
    student: TestClient, fake: FakeGitHub, db_session: Session, headers: dict[str, str]
) -> None:
    add(student)
    before = row(db_session).details
    fake.override("/repos/team/shop/languages", 403, headers)

    assert import_github(student).status_code == 200
    assert row(db_session).details == before


def test_an_added_repo_that_is_gone_is_deleted(
    student: TestClient, fake: FakeGitHub, cache: Path
) -> None:
    for number, change in enumerate((lambda: fake.override("/repos/team/shop", 404),
                                     lambda: fake.answer(SEARCH, []))):  # fmt: skip
        fake.add_team_repo()
        assert add(student).status_code == 200, number
        change()
        assert import_github(student).status_code == 200
        assert "team/shop" not in titles(student)
        assert not cached(cache, "team/shop")


def test_a_renamed_added_repo_keeps_its_row(
    student: TestClient, fake: FakeGitHub, db_session: Session, cache: Path
) -> None:
    source_id = add(student).json()["id"]
    fake.add_team_repo("team/store")
    fake.override("/repos/team/shop", 301, {"Location": "https://api.github.com/repositories/7"})
    fake.answer("/repositories/7", team_repo("team/store"))

    import_github(student)

    assert str(row(db_session, "team/store").id) == source_id
    assert not cached(cache, "team/shop")


def test_own_repo_added_by_name_is_stored_once_and_stays(
    student: TestClient, fake: FakeGitHub
) -> None:
    listing = fake.responses[LISTING]["body"]
    fake.answer("/repos/test-student/shop-api", listing[0])

    assert add(student, "test-student/shop-api").status_code == 200
    assert facts(student, "test-student/shop-api")["added_by_user"]
    import_github(student)
    assert len(student.get("/sources").json()) == 4
    assert facts(student, "test-student/shop-api")["added_by_user"]
    fake.answer(LISTING, listing[1:])  # pushed out of the list by newer repos
    import_github(student)
    assert "test-student/shop-api" in titles(student)


def test_another_username_drops_the_added_repos(
    student: TestClient, fake: FakeGitHub, cache: Path
) -> None:
    add(student)
    fake.answer(LISTING.replace("test-student", "other-student"), [])

    assert import_github(student, "other-student").json() == []
    assert titles(student) == set()
    assert not cached(cache, "team/shop") and not cached(cache, "test-student")


def test_a_failed_import_changes_nothing(
    student: TestClient, fake: FakeGitHub, db_session: Session
) -> None:
    add(student)
    fake.override(LISTING, 503)

    assert import_github(student).status_code == 502
    assert len(titles(student)) == 5


def cached(cache: Path, text: str) -> list[str]:
    files = [path.read_text(encoding="utf-8") for path in cache.iterdir()]
    return [file for file in files if text in file]


def test_removing_an_added_repo_is_for_good(
    student: TestClient, fake: FakeGitHub, cache: Path
) -> None:
    source_id = add(student).json()["id"]
    assert cached(cache, "team/shop")

    assert student.delete(f"/sources/{source_id}").status_code == 204

    assert not cached(cache, "team/shop")
    import_github(student)
    assert "team/shop" not in titles(student)


def test_other_users_repos_are_not_touched(student: TestClient, db_session: Session) -> None:
    add(student)
    sign_up(student, "second@example.com")  # logs the second user in
    give_consent(student)
    import_github(student)

    assert "team/shop" not in titles(student)
    second_id = add(student).json()["id"]
    assert student.delete(f"/sources/{second_id}").status_code == 204
    assert str(row(db_session).id) != second_id


# --- the request limit -------------------------------------------------------------------


def import_everything(
    session: Session, fake: FakeGitHub, cache: Path, own: int
) -> tuple[list[str], list[Source]]:
    """An import with `own` shared repos and all the added ones: requests and result."""
    account = Account([ME, MATE], count=own, files=20)
    for number in range(MAX_ADDED_REPOS):
        account.add_team_repo(f"team/r{number}")
    fake.responses = account.responses
    user = session.scalars(select(User)).one()
    client = fake.client(cache, cache_seconds=0)
    saved = github_imports.import_github(
        session, user, "test-student", client=client, max_repos=own
    )
    return fake.api_requests, list(saved)


@pytest.mark.parametrize(("own", "refreshed"), [(10, 0), (3, 3)])
def test_import_with_added_repos_stays_within_sixty_requests(
    student: TestClient,
    fake: FakeGitHub,
    db_session: Session,
    cache: Path,
    own: int,
    refreshed: int,
) -> None:
    for number in range(MAX_ADDED_REPOS):
        fake.add_team_repo(f"team/r{number}")
        add(student, f"team/r{number}")
    fake.requests.clear()

    requests, saved = import_everything(db_session, fake, cache, own)

    assert len(requests) <= 60
    assert len(saved) == own + MAX_ADDED_REPOS  # those not read again are still there
    assert len({r for r in requests if r.startswith("/repos/team/") and r.count("/") == 3}) == (
        refreshed
    )


def test_consent_withdrawn_while_github_answers(
    student: TestClient, fake: FakeGitHub, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = added_repos.fetch_repo

    def slow(*args: Any) -> Any:
        repo = real(*args)
        assert student.delete("/profile/github-consent").status_code == 204
        return repo

    monkeypatch.setattr(added_repos, "fetch_repo", slow)
    assert error_code(add(student)) == "github_consent_required"
    assert titles(student) == set()


def test_weekly_resync_refreshes_added_repos_and_keeps_them_when_github_fails(
    student: TestClient, fake: FakeGitHub, db_session: Session, cache: Path
) -> None:
    add(student)
    user = db_session.scalars(select(User)).one()
    sources = Sources(
        github=fake.client(cache, cache_seconds=0),
        fetcher=SafeFetcher(httpx.Client(transport=httpx.MockTransport(lambda _: None))),  # type: ignore[arg-type,return-value]
        max_repos=20,
    )
    fake.answer("/repos/team/shop/languages", {"Go": 5})
    resync_user(db_session, user, sources)
    assert row(db_session).details["languages"] == {"Go": 5}

    before = row(db_session).details
    fake.override("/repos/team/shop", 503)
    resync_user(db_session, user, sources)  # their own repos are still refreshed
    assert row(db_session).details == before

    fake.override(LISTING, 503)
    with pytest.raises(ResyncFailedError):
        resync_user(db_session, user, sources)
    assert row(db_session).details == before
