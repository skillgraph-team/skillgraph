"""A fake GitHub for tests (M3.6): answers from saved responses, never the network.

`FakeGitHub()` loads `test_student.json` (made-up account `test-student`). Use
`fake.client(cache_dir)` to get a real `GitHubClient` whose requests go to the fake.

- `fake.requests` lists the paths asked for, to check how many requests were made.
- `fake.override(key, status, headers)` changes one answer, e.g. to a rate-limit error.
- A request with the saved ETag in If-None-Match gets 304, as on the real GitHub.
- Files come from the file host (`raw.githubusercontent.com`): their keys start with
  `raw:`, e.g. `raw:/test-student/shop-api/main/README.md`, and their body is the text.
  `fake.api_requests` leaves them out: they don't count in the API's request limit.
- Any request that has no saved answer fails the test (nothing goes to the live API).
"""

import json
from pathlib import Path
from typing import Any

import httpx

from app.ingestion.github_client import RAW_HOST, GitHubClient

SAVED = Path(__file__).resolve().parent / "test_student.json"
BASE_URL = "https://api.github.com"


def key_of(request: httpx.Request) -> str:
    query = (
        "&".join(sorted(str(request.url.query, "ascii").split("&"))) if request.url.query else ""
    )
    host = "raw:" if request.url.host == RAW_HOST else ""
    return host + request.url.path + (f"?{query}" if query else "")


def team_repo(name: str, **changes: Any) -> dict[str, Any]:
    owner = name.split("/")[0]
    return {
        "full_name": name,
        "owner": {"login": owner},
        "html_url": f"https://github.com/{name}",
        "fork": False,
        "private": False,
        "default_branch": "main",
        "pushed_at": "2026-11-01T09:00:00Z",
        **changes,
    }


class FakeGitHub:
    def __init__(self) -> None:
        self.responses: dict[str, dict[str, Any]] = json.loads(SAVED.read_text(encoding="utf-8"))[
            "responses"
        ]
        self.requests: list[str] = []
        self.seen_headers: list[httpx.Headers] = []

    @property
    def api_requests(self) -> list[str]:
        return [key for key in self.requests if not key.startswith("raw:")]

    def answer(self, key: str, body: Any) -> None:
        self.responses[key] = {"status": 200, "headers": {}, "body": body}

    def add_team_repo(self, name: str = "team/shop") -> None:
        """A repo of others where test-student wrote api/routes.py, and a classmate
        web/App.tsx. A bot has commits too."""
        repo, raw = f"/repos/{name}", f"raw:/{name}/main"
        search = f"{repo}/commits?author=test-student"
        files = {
            "api/routes.py": "from fastapi import APIRouter\n\nrouter = APIRouter()\n" * 9,
            "web/App.tsx": 'export const App = () => <main className="shop">Shop</main>;\n' * 9,
        }
        self.answer(repo, team_repo(name))
        self.answer(f"{repo}/languages", {"Python": 7_000, "TypeScript": 3_000})
        self.answer(
            f"{repo}/contributors?anon=1&per_page=100",
            [
                {"login": "a-classmate", "type": "User", "contributions": 30},
                {"login": "test-student", "type": "User", "contributions": 10},
                {"login": "dependabot[bot]", "type": "Bot", "contributions": 60},
            ],
        )
        tree = [{"path": p, "type": "blob", "size": len(text)} for p, text in files.items()]
        self.answer(f"{repo}/git/trees/main?recursive=1", {"tree": tree})
        self.answer(f"{search}&per_page=100", [{"commit": {"message": "Made-with: Cursor"}}])
        for path, text in files.items():
            self.answer(f"{raw}/{path}", text)
            mine = [{"sha": "1"}] if path == "api/routes.py" else []
            self.answer(f"{search}&path={path.replace('/', '%2F')}&per_page=1", mine)

    def override(self, key: str, status: int, headers: dict[str, str] | None = None) -> None:
        self.responses[key] = {"status": status, "headers": headers or {}, "body": None}

    def handle(self, request: httpx.Request) -> httpx.Response:
        key = key_of(request)
        self.requests.append(key)
        self.seen_headers.append(request.headers)
        if key not in self.responses:
            raise AssertionError(f"unexpected GitHub request {key} (tests never use the live API)")
        saved = self.responses[key]
        etag = saved["headers"].get("ETag")
        if etag and request.headers.get("If-None-Match") == etag:
            return httpx.Response(304, headers={"ETag": etag})
        if saved["body"] is None:
            return httpx.Response(saved["status"], headers=saved["headers"])
        content = {"text" if key.startswith("raw:") else "json": saved["body"]}
        return httpx.Response(saved["status"], headers=saved["headers"], **content)

    def client(
        self,
        cache_dir: Path,
        *,
        cache_seconds: int = 3600,
        token: str | None = None,
        clock: Any = None,
    ) -> GitHubClient:
        http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(self.handle))
        extra = {"clock": clock} if clock else {}
        return GitHubClient(
            http, cache_dir=cache_dir, cache_seconds=cache_seconds, token=token, **extra
        )
