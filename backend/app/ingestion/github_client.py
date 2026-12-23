"""A small client for GitHub's public REST API (M3.6), with a response cache and clear
errors for the rate limit. Only GET requests, only public data (D-009).

`GitHubClient.get(path)` returns the JSON body, or None when GitHub has nothing there
(404 not found, 409 empty repository, 204 no content). It raises:
- `GitHubRateLimitError` when GitHub's request limit is used up (`reset_at` says when
  it refills). We never wait for it: the limit can take up to an hour to refill.
- `GitHubUnavailableError` when GitHub can't be reached or answers with an error.

A renamed repo answers with a redirect: it's followed on the same host only, at most
MAX_REDIRECTS times, and the answer is saved under the address we asked for.

`GitHubClient.get_raw(repo, branch, path)` returns a file's text from GitHub's file host
(RAW_HOST), or None (M18.2). That host doesn't count in the API's request limit. It never
gets our token, and we stop reading a file after RAW_MAX_BYTES. Same cache, same errors.

**Cache.** Every answer is saved as a JSON file in `cache_dir`, named after a hash of
the URL. Within `cache_seconds` the saved answer is used and GitHub isn't asked at all.
After that, the request carries the saved ETag (a version tag GitHub sent with the
answer). If nothing changed, GitHub replies 304 "not modified" and we reuse the saved
body. GitHub's docs say a 304 doesn't count against the limit when a token is sent. The
cache holds public data only, never the token.

Tests pass an `httpx.Client` with a fake transport (saved answers), so they never
reach the network.
"""

import hashlib
import json
import logging
import os
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

import httpx

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 15.0
MAX_REDIRECTS = 2
RAW_HOST = "raw.githubusercontent.com"
RAW_MAX_BYTES = 400_000
_MISSING = (404, 409, 204, 451)
"""Not found, empty repository, no content, blocked for legal reasons: "nothing there"."""


class GitHubError(Exception):
    """Base class. `code` is what the API sends back."""

    code = "github_error"


class GitHubRateLimitError(GitHubError):
    code = "github_rate_limited"

    def __init__(self, reset_at: datetime | None) -> None:
        super().__init__("GitHub rate limit reached")
        self.reset_at = reset_at


class GitHubUnavailableError(GitHubError):
    code = "github_unavailable"


@dataclass(frozen=True)
class RawFile:
    text: str
    """Decoded as UTF-8; bytes that aren't become the replacement character."""
    truncated: bool
    """The file is longer than RAW_MAX_BYTES: this is its start."""


class GitHubClient:
    def __init__(
        self,
        http: httpx.Client,
        *,
        cache_dir: Path,
        cache_seconds: int,
        token: str | None = None,
        clock: Any = time.time,
    ) -> None:
        self._http = http
        self._cache_dir = cache_dir
        self._cache_seconds = cache_seconds
        self._token = token or None
        self._clock = clock  # replaced in tests to pretend time has passed
        self.api_requests = 0
        """Requests really sent to the API so far: what counts in GitHub's limit."""

    @property
    def has_token(self) -> bool:
        """With a token GitHub allows 5000 requests an hour, without one 60."""
        return self._token is not None

    def get(self, path: str, params: dict[str, str | int] | None = None) -> Any:
        url = str(self._http.build_request("GET", path, params=params).url)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return self._fetch(url, headers, _json_body)

    def get_raw(self, repo: str, branch: str, path: str) -> RawFile | None:
        """A file's text. `repo` is `owner/name`. No token: this isn't the API's host."""
        url = f"https://{RAW_HOST}/{quote(repo)}/{quote(branch)}/{quote(path)}"
        body = self._fetch(url, {}, _raw_body)
        return None if body is None else RawFile(**body)

    def forget_repos(self, repos: Iterable[str]) -> None:
        forget_cached_repos(self._cache_dir, repos)

    def forget_user(self, username: str, repos: Iterable[str] = ()) -> None:
        forget_cached_user(self._cache_dir, username, repos)

    def _fetch(
        self, url: str, headers: dict[str, str], read_body: Callable[[httpx.Response], Any]
    ) -> Any:
        """The saved answer if it's fresh, otherwise GitHub's, read by `read_body`."""
        cached = self._read_cache(url)
        if cached and self._clock() - cached["saved_at"] < self._cache_seconds:
            return cached["body"]
        if cached and cached.get("etag"):
            headers = {**headers, "If-None-Match": cached["etag"]}
        try:
            with self._open(url, headers) as response:
                etag = response.headers.get("ETag")
                if response.status_code == 304 and cached:
                    body = cached["body"]
                    etag = etag or cached.get("etag")  # a 304 need not repeat it: keep ours
                elif response.status_code == 200:
                    body = read_body(response)
                elif response.status_code in _MISSING or _is_too_large(response):
                    body = None
                elif _is_rate_limited(response):
                    raise GitHubRateLimitError(_reset_time(response))
                else:
                    logger.warning("GitHub answered %s for a request", response.status_code)
                    raise GitHubUnavailableError
        except httpx.HTTPError as error:
            logger.warning("GitHub request failed: %s", type(error).__name__)
            raise GitHubUnavailableError from error
        self._write_cache(url, body, etag)
        return body

    @contextmanager
    def _open(self, url: str, headers: dict[str, str]) -> Iterator[httpx.Response]:
        """The answer, after following redirects on the same host: the token goes nowhere
        else. Any other redirect is returned as it is, which counts as an error."""
        address = httpx.URL(url)
        for hop in range(MAX_REDIRECTS + 1):
            if address.host != RAW_HOST:
                self.api_requests += 1
            with self._http.stream(
                "GET", address, headers=headers, timeout=TIMEOUT_SECONDS, follow_redirects=False
            ) as response:
                if response.has_redirect_location and hop < MAX_REDIRECTS:
                    target = address.join(response.headers["location"])
                    if (target.scheme, target.netloc) == (address.scheme, address.netloc):
                        address = target
                        continue
                yield response
                return

    # --- cache files -----------------------------------------------------------

    def _cache_file(self, url: str) -> Path:
        return self._cache_dir / f"{hashlib.sha256(url.encode()).hexdigest()}.json"

    def _read_cache(self, url: str) -> dict[str, Any] | None:
        path = self._cache_file(url)
        if not path.exists():
            return None
        try:
            entry: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None  # a broken cache file is just ignored and rewritten
        return entry

    def _write_cache(self, url: str, body: Any, etag: str | None) -> None:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        entry = {"url": url, "saved_at": self._clock(), "etag": etag, "body": body}
        path = self._cache_file(url)
        # Written aside, then moved in place: a reader never sees half a file.
        temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        temporary.write_text(json.dumps(entry), encoding="utf-8")
        os.replace(temporary, path)


def _json_body(response: httpx.Response) -> Any:
    response.read()
    try:
        return response.json()
    except ValueError:  # not JSON (a proxy's error page): GitHub isn't answering
        logger.warning("GitHub answered 200 with a body that isn't JSON")
        raise GitHubUnavailableError from None


def _raw_body(response: httpx.Response) -> dict[str, Any]:
    """The fields of a `RawFile`. A huge file is cut off, not downloaded."""
    data = bytearray()
    for chunk in response.iter_bytes():
        data += chunk
        if len(data) > RAW_MAX_BYTES:
            break
    text = bytes(data[:RAW_MAX_BYTES]).decode("utf-8", errors="replace")
    return {"text": text, "truncated": len(data) > RAW_MAX_BYTES}


def _is_too_large(response: httpx.Response) -> bool:
    """For a huge history (linux) GitHub refuses to list the contributors, with a 403."""
    return response.status_code == 403 and b"is too large to list" in response.read()


def _is_rate_limited(response: httpx.Response) -> bool:
    """GitHub signals the limit with 403 or 429, plus either "0 requests left" or a
    Retry-After header (its "secondary" limit for bursts)."""
    if response.status_code not in (403, 429):
        return False
    return response.headers.get("x-ratelimit-remaining") == "0" or (
        "retry-after" in response.headers
    )


def _reset_time(response: httpx.Response) -> datetime | None:
    if "retry-after" in response.headers:
        try:
            return datetime.fromtimestamp(time.time() + int(response.headers["retry-after"]), UTC)
        except ValueError:
            return None
    try:
        return datetime.fromtimestamp(int(response.headers["x-ratelimit-reset"]), UTC)
    except (KeyError, ValueError):
        return None


def forget_cached_user(cache_dir: Path, username: str, repos: Iterable[str] = ()) -> int:
    """Delete the saved answers about one GitHub user (M3.9: account deletion and withdrawn
    consent): their repo list, their repos and the files in them, and the searches for their
    commits in anyone's repo. `repos` (`owner/name`): other people's repos they added, whose
    answers go too. Returns how many files went."""
    user = username.lower()
    names = [repo.lower() for repo in repos]
    return _forget(cache_dir, lambda url: _is_about(url, user, names))


def forget_cached_repos(cache_dir: Path, repos: Iterable[str]) -> int:
    """Delete the saved answers about these repos (`owner/name`), files included."""
    names = [repo.lower() for repo in repos]
    return _forget(cache_dir, lambda url: _is_in_repo(url, names))


def _forget(cache_dir: Path, matches: Callable[[str], bool]) -> int:
    if not cache_dir.exists():
        return 0
    removed = 0
    for path in cache_dir.glob("*.json"):
        try:
            url = json.loads(path.read_text(encoding="utf-8")).get("url", "")
        except (OSError, ValueError):
            url = ""  # unreadable: can't tell whose it is, so delete it to be safe
        if not url or matches(url):
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def _is_about(url: str, user: str, repos: list[str]) -> bool:
    """`user` and `repos` in lower case. A user's name alone stands for all their repos."""
    parts = urlsplit(url.lower())
    if parts.hostname != RAW_HOST and parts.path.startswith(f"/users/{user}/"):
        return True
    return _is_in_repo(url, [user, *repos]) or user in parse_qs(parts.query).get("author", [])


def _is_in_repo(url: str, repos: list[str]) -> bool:
    parts = urlsplit(url.lower())
    base = "/" if parts.hostname == RAW_HOST else "/repos/"
    # The added "/" makes a repo's own address match, but not a longer repo name.
    return f"{parts.path}/".startswith(tuple(f"{base}{repo}/" for repo in repos))
