"""Tests for the GitHub client (M3.6): the cache, ETags, the rate limit, the token.
All answers come from the fake GitHub; nothing reaches the network."""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.ingestion.github_client import (
    RAW_MAX_BYTES,
    GitHubClient,
    GitHubRateLimitError,
    GitHubUnavailableError,
    forget_cached_repos,
    forget_cached_user,
)
from tests.fixtures.github.fake_github import BASE_URL, FakeGitHub

LANGUAGES = "/repos/test-student/shop-api/languages"


class Clock:
    """Time that only moves when the test says so."""

    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def test_returns_the_json_body(tmp_path: Path) -> None:
    client = FakeGitHub().client(tmp_path)

    assert client.get(LANGUAGES) == {"Python": 9000, "Shell": 600, "Dockerfile": 400}


@pytest.mark.parametrize(
    "path",
    [
        "/repos/test-student/empty-repo/readme",  # 404
        "/repos/test-student/empty-repo/git/trees/main?recursive=1",  # 409 empty repo
        "/repos/test-student/empty-repo/contributors?anon=1&per_page=100",  # 204
    ],
)
def test_nothing_there_is_none(tmp_path: Path, path: str) -> None:
    assert FakeGitHub().client(tmp_path).get(path) is None


def test_fresh_cached_answer_is_reused_without_asking_github(tmp_path: Path) -> None:
    fake = FakeGitHub()
    clock = Clock()
    client = fake.client(tmp_path, cache_seconds=60, clock=clock)

    first = client.get(LANGUAGES)
    clock.now += 59
    second = client.get(LANGUAGES)

    assert first == second
    assert fake.requests == [LANGUAGES]


def test_old_cached_answer_is_checked_with_its_etag(tmp_path: Path) -> None:
    fake = FakeGitHub()
    clock = Clock()
    client = fake.client(tmp_path, cache_seconds=60, clock=clock)
    first = client.get(LANGUAGES)

    clock.now += 61
    again = client.get(LANGUAGES)

    assert again == first
    assert len(fake.requests) == 2
    etag = fake.responses[LANGUAGES]["headers"]["ETag"]
    assert fake.seen_headers[1]["If-None-Match"] == etag  # GitHub answered 304


def test_cache_survives_a_new_client(tmp_path: Path) -> None:
    """The cache is files on disk, so a server restart doesn't empty it."""
    fake = FakeGitHub()
    fake.client(tmp_path).get(LANGUAGES)

    fake.client(tmp_path).get(LANGUAGES)

    assert fake.requests == [LANGUAGES]


def test_broken_cache_file_is_ignored(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.client(tmp_path).get(LANGUAGES)
    for file in tmp_path.iterdir():
        file.write_text("not json", encoding="utf-8")

    assert fake.client(tmp_path).get(LANGUAGES) == {"Python": 9000, "Shell": 600, "Dockerfile": 400}


def test_rate_limit_says_when_it_resets(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.override(LANGUAGES, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1795683398"})

    with pytest.raises(GitHubRateLimitError) as caught:
        fake.client(tmp_path).get(LANGUAGES)

    assert caught.value.reset_at == datetime.fromtimestamp(1795683398, UTC)


def test_secondary_rate_limit_uses_retry_after(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.override(LANGUAGES, 429, {"retry-after": "30"})

    with pytest.raises(GitHubRateLimitError) as caught:
        fake.client(tmp_path).get(LANGUAGES)

    assert caught.value.reset_at is not None


def test_rate_limit_error_is_not_cached(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.override(LANGUAGES, 403, {"x-ratelimit-remaining": "0"})
    with pytest.raises(GitHubRateLimitError):
        fake.client(tmp_path).get(LANGUAGES)

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("status", [500, 503, 403, 401])
def test_other_errors_mean_github_is_unavailable(tmp_path: Path, status: int) -> None:
    fake = FakeGitHub()
    fake.override(LANGUAGES, status)

    with pytest.raises(GitHubUnavailableError):
        fake.client(tmp_path).get(LANGUAGES)


def test_network_failure_means_github_is_unavailable(tmp_path: Path) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no network")

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(fail))
    client = GitHubClient(http, cache_dir=tmp_path, cache_seconds=60)

    with pytest.raises(GitHubUnavailableError):
        client.get(LANGUAGES)


def test_token_is_sent_but_never_cached(tmp_path: Path) -> None:
    fake = FakeGitHub()

    fake.client(tmp_path, token="ghp_secret_test_token").get(LANGUAGES)

    assert fake.seen_headers[0]["Authorization"] == "Bearer ghp_secret_test_token"
    for file in tmp_path.iterdir():
        assert "ghp_secret_test_token" not in file.read_text(encoding="utf-8")


def test_no_token_sends_no_authorization(tmp_path: Path) -> None:
    fake = FakeGitHub()

    fake.client(tmp_path, token="").get(LANGUAGES)

    assert "Authorization" not in fake.seen_headers[0]


def test_forget_cached_user_deletes_only_that_users_answers(tmp_path: Path) -> None:
    fake = FakeGitHub()
    client = fake.client(tmp_path)
    client.get(LANGUAGES)
    client.get("/users/test-student/repos", {"type": "owner", "sort": "pushed", "per_page": 20})
    fake.responses["/repos/someone-else/app/languages"] = fake.responses[LANGUAGES]
    client.get("/repos/someone-else/app/languages")

    removed = forget_cached_user(tmp_path, "Test-Student")

    assert removed == 2
    assert len(list(tmp_path.iterdir())) == 1  # someone-else's answer stays


def test_forget_cached_user_without_a_cache_folder(tmp_path: Path) -> None:
    assert forget_cached_user(tmp_path / "missing", "test-student") == 0


class NoEtagOn304(FakeGitHub):
    def handle(self, request: httpx.Request) -> httpx.Response:
        response = super().handle(request)
        if response.status_code == 304:
            return httpx.Response(304)  # allowed: a 304 need not repeat the ETag
        return response


def test_a_304_without_an_etag_keeps_the_saved_one(tmp_path: Path) -> None:
    """Audit fix: the saved ETag was replaced by None, so later checks downloaded again."""
    fake = NoEtagOn304()
    clock = Clock()
    client = fake.client(tmp_path, cache_seconds=60, clock=clock)
    client.get(LANGUAGES)
    for _ in range(2):
        clock.now += 61
        client.get(LANGUAGES)
    etag = fake.responses[LANGUAGES]["headers"]["ETag"]
    assert [h.get("If-None-Match") for h in fake.seen_headers] == [None, etag, etag]


def test_a_200_that_isnt_json_is_github_unavailable(tmp_path: Path) -> None:
    """Audit fix: a proxy's HTML error page crashed the import with a JSON error."""
    fake = FakeGitHub()

    def html(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>proxy error</html>")

    fake.handle = html  # type: ignore[method-assign]
    with pytest.raises(GitHubUnavailableError):
        fake.client(tmp_path, cache_seconds=0).get(LANGUAGES)


RAW_README = "raw:/test-student/shop-api/main/README.md"


def test_raw_file_is_cached_and_never_gets_the_token(tmp_path: Path) -> None:
    fake = FakeGitHub()
    clock = Clock()
    client = fake.client(tmp_path, cache_seconds=60, token="ghp_secret_test_token", clock=clock)

    first = client.get_raw("test-student/shop-api", "main", "README.md")
    again = client.get_raw("test-student/shop-api", "main", "README.md")
    clock.now += 61
    checked = client.get_raw("test-student/shop-api", "main", "README.md")  # a 304

    assert first is not None and first.text.startswith("# shop-api") and not first.truncated
    assert first == again == checked
    assert fake.requests == [RAW_README, RAW_README]
    assert all("Authorization" not in headers for headers in fake.seen_headers)


def test_raw_address_is_quoted(tmp_path: Path) -> None:
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(404)

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handle))
    client = GitHubClient(http, cache_dir=tmp_path, cache_seconds=60)

    assert client.get_raw("me/app", "feature/a#1", "pages/[id]/été ?100%.ts") is None
    assert seen == [
        "https://raw.githubusercontent.com/me/app/feature/a%231/"
        "pages/%5Bid%5D/%C3%A9t%C3%A9%20%3F100%25.ts"
    ]


def test_a_renamed_repo_is_followed_on_the_same_host_only(tmp_path: Path) -> None:
    seen: list[str] = []
    targets = {
        "/repos/old/app": "https://api.github.com/repositories/7",
        "/repos/evil/app": "https://evil.example/steal",
        "/repos/loop/app": "https://api.github.com/repos/loop/app",
    }

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        if request.url.path in targets:
            return httpx.Response(301, headers={"Location": targets[request.url.path]})
        return httpx.Response(200, json={"full_name": "new/app"})

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handle))
    client = GitHubClient(http, cache_dir=tmp_path, cache_seconds=60, token="ghp_test")

    assert client.get("/repos/old/app") == {"full_name": "new/app"}
    assert client.api_requests == 2
    assert forget_cached_repos(tmp_path, ["Old/App"]) == 1  # saved under the name we asked for
    for path in ("/repos/evil/app", "/repos/loop/app"):
        with pytest.raises(GitHubUnavailableError):
            client.get(path)
    assert set(seen) == {"api.github.com"} and len(seen) == 2 + 1 + 3


def test_huge_raw_file_is_cut_off(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.answer(RAW_README, "a" * (RAW_MAX_BYTES + 1))

    file = fake.client(tmp_path).get_raw("test-student/shop-api", "main", "README.md")

    assert file is not None and file.truncated and len(file.text) == RAW_MAX_BYTES


def test_contributors_of_a_huge_repo_are_nothing_not_an_error(tmp_path: Path) -> None:
    """GitHub refuses to list them (torvalds/linux) with a 403: it failed the import."""
    message = "The history or contributor list is too large to list contributors for this repo"
    http = httpx.Client(
        base_url=BASE_URL,
        transport=httpx.MockTransport(lambda _: httpx.Response(403, json={"message": message})),
    )
    client = GitHubClient(http, cache_dir=tmp_path, cache_seconds=60)

    assert client.get("/repos/torvalds/linux/contributors") is None


def test_forget_cached_user_covers_files_team_repos_and_commit_searches(tmp_path: Path) -> None:
    fake = FakeGitHub()
    client = fake.client(tmp_path)
    gone = [
        "raw:/test-student/shop-api/main/README.md",
        "raw:/team/shop/main/app.py",
        "/repos/team/shop",
        "/repos/team/shop/languages",
        "/repos/other/app/commits?author=Test-Student&per_page=1",
    ]
    stays = [
        "raw:/team/shop-two/main/app.py",
        "raw:/users/test-student/main/app.py",  # an account named "users"
        "/repos/team/shop-two/languages",
        "/repos/other/app/commits?author=someone&per_page=1",
    ]
    for key in gone + stays:
        fake.answer(key, "text" if key.startswith("raw:") else [])
        if key.startswith("raw:"):
            owner, name, branch, path = key.removeprefix("raw:/").split("/")
            client.get_raw(f"{owner}/{name}", branch, path)
        else:
            client.get(key)

    assert forget_cached_user(tmp_path, "test-student", ["Team/Shop"]) == len(gone)
    assert len(list(tmp_path.iterdir())) == len(stays)
