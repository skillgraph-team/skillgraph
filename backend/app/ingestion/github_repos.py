"""Collects what we need from a GitHub user's public repos (M3.6). No database here:
`fetch_repos` returns one `RepoInfo` per repo of the user, and app/services/github_imports.py
saves them. `fetch_repo` reads one repo the user names, often a team's (M18.4).

For each repo owned by the username (most recently pushed first, at most `max_repos`):
- always: name, fork flag, topics, description, and the language byte counts
  (`/languages`), turned into shares in %. The evidence model's 10 % rule uses these.
- for repos that are **not forks** only (a fork never supports a skill, so its details
  would cost requests for nothing):
  - commit counts from `/contributors`: the user's commits and everyone's. This is
    the "how much of the code did they write" signal. It counts commits on the
    default branch, first 100 contributors only, those without a GitHub account included
    (GitHub calls them anonymous: the commit's email belongs to no account).
  - the file list (`/git/trees`), used to find the README, the dependency files
    (requirements.txt, pyproject.toml, package.json, pom.xml; up to MAX_DEPENDENCY_FILES,
    not in folders of installed or generated code) and a few code files (code_files.py);
  - which of those code files the user wrote in (`_authorship`, evidence model 3.2b);
  - the AI tools credited in the messages of the user's last 100 commits. Only the counts
    and the tools' names are kept.

File texts are kept exactly as they are (only NUL characters are removed, which
PostgreSQL can't store), so line numbers stay right for evidence locations.

**Requests.** The files come from GitHub's file host, which doesn't count in the API's
limit (60 an hour without a token). The API is asked once for the repo list, once per fork
and at most 4 times per other repo, plus the authorship checks: at most
MAX_CHECKS_PER_REPO in a repo with several contributors and MAX_CHECKS_PER_IMPORT in all,
of which every later repo keeps one, so that no repo loses all its code to the first ones.
So 10 repos cost at most 1 + 40 + 18 = 59. With a token every chosen file is checked.
One repo by name costs at most REPO_REQUESTS.

**Failures.** The API failing stops the import, and nothing is saved; except for the commit
searches, which GitHub can't answer for a huge repo (linux): then the unchecked files or the
AI credit are left out. A file that can't be
downloaded is left out; after MAX_FAILED_DOWNLOADS of them the file host counts as down and
the import stops too, rather than replace good data with an empty import.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

from pydantic import BaseModel

from app.ingestion.ai_credits import credited_tools
from app.ingestion.code_files import (
    MAX_CODE_FILES,
    NOTEBOOK,
    SKIPPED_FOLDERS,
    ChosenFile,
    choose_code_files,
    looks_generated,
    unread_languages,
)
from app.ingestion.github_client import (
    GitHubClient,
    GitHubError,
    GitHubUnavailableError,
    RawFile,
)
from app.ingestion.notebooks import notebook_code

logger = logging.getLogger(__name__)

DEPENDENCY_FILES = frozenset({"requirements.txt", "pyproject.toml", "package.json", "pom.xml"})
MAX_DEPENDENCY_FILES = 5
MAX_FILE_CHARS = 100_000
"""Longer READMEs and dependency files are cut here (and marked `truncated`)."""
MAX_CODE_CHARS = 20_000
"""Longer code files are cut at the last whole line before this."""
MAX_CONTRIBUTORS = 100
MAX_COMMITS_READ = 100
MAX_CHECKS_PER_REPO = 6
MAX_CHECKS_PER_IMPORT = 18
REPO_REQUESTS = 13
"""The most `fetch_repo` costs without a token: the repo, two redirects if it was renamed, the
user's commits, languages, contributors, file list, and 6 authorship checks."""
MAX_FAILED_DOWNLOADS = 3
README_FOLDERS = (".github", ".", "docs")
README_TYPES = (".md", ".markdown", ".rst", ".adoc", ".asciidoc", ".org", ".txt", "")
"""Both in order of preference. "README.fr.md" counts too, after "README.md"."""


class GitHubUserNotFoundError(GitHubError):
    code = "github_user_not_found"


class RepoNotFoundError(GitHubError):
    """No public repo with this name."""

    code = "github_repo_not_found"


class RepoIsForkError(GitHubError):
    code = "github_repo_is_fork"


class NoCommitsInRepoError(GitHubError):
    """None that GitHub links to the user's account."""

    code = "github_repo_no_commits"


class RepoFile(BaseModel):
    path: str
    content: str
    truncated: bool = False


class Commits(BaseModel):
    """How many each made, without bots. 0 of 0: GitHub can't say."""

    by_user: int
    total: int


class CodeFile(RepoFile):
    """A source or configuration file of the repo (M18.2, D-048)."""

    language: str | None = None
    """GitHub's name for its language ("Python"), or None for a configuration file."""
    authored: bool | None = None
    """Did the user write in this file? Evidence model §3.2b; None: GitHub can't say."""


class AiCredit(BaseModel):
    """AI tools credited in the user's commit messages. Information only (D-048)."""

    commits_checked: int
    commits_credited: int
    tools: list[str]


class RepoInfo(BaseModel):
    full_name: str
    owner: str
    html_url: str
    description: str | None
    is_fork: bool
    is_archived: bool
    default_branch: str | None
    pushed_at: datetime | None
    topics: list[str]
    languages: dict[str, int]
    """Bytes of code per language, as GitHub counts them."""
    language_shares: dict[str, float]
    """The same as % of the repo's code, one decimal: {"Python": 90.0}."""
    commits: Commits | None = None
    readme: RepoFile | None = None
    dependency_files: list[RepoFile] = []
    code_files: list[CodeFile] = []
    unread_languages: list[str] | None = None
    """Languages the user may have written without us seeing it: files that aren't in
    `code_files` (over a limit, not checked, not downloaded), or commits linked to no
    account. None: an import before M18.9."""
    ai_credit: AiCredit | None = None
    added_by_user: bool = False
    """A repo the user added by name (a team repo, M18.4), not one from their own list."""
    file_list_truncated: bool = False
    """True when GitHub cut the file list short (very large repos)."""


@dataclass
class _Import:
    """What one import may still spend."""

    client: GitHubClient
    username: str
    """In lower case."""
    checks_left: int
    checks_per_repo: int
    repos_left: int
    """After the one being read."""
    failed_downloads: int = 0


def fetch_repos(client: GitHubClient, username: str, *, max_repos: int) -> list[RepoInfo]:
    listing = client.get(
        f"/users/{username}/repos", {"type": "owner", "sort": "pushed", "per_page": max_repos}
    )
    if listing is None:
        raise GitHubUserNotFoundError
    run = _new_import(client, username, max_repos)
    listing = listing[:max_repos]
    repos = []
    for number, repo in enumerate(listing, start=1):
        run.repos_left = sum(not later["fork"] for later in listing[number:])
        repos.append(_fetch_repo(run, repo))
    return repos


def fetch_repo(client: GitHubClient, username: str, full_name: str) -> RepoInfo:
    """One repo by its name, usually someone else's, that the user has commits in. A renamed
    repo comes back under its new name. Raises the errors above. "Not found" and "no commits"
    aren't kept in the cache: the user can put it right and try again at once."""
    repo = client.get(f"/repos/{full_name}")
    if repo is None or repo.get("private"):  # our token may see private repos: never read them
        client.forget_repos([full_name])
        raise RepoNotFoundError
    if repo["fork"]:
        raise RepoIsForkError
    run = _new_import(client, username, 1)
    # Asked first: it's the only sure answer (the contributor list stops at 100 people and
    # can be hours old), and most wrong names end here.
    commits = _user_commits(run, repo["full_name"], {"per_page": MAX_COMMITS_READ})
    if commits is None:
        raise GitHubUnavailableError
    if not commits:
        client.forget_repos([full_name, repo["full_name"]])
        raise NoCommitsInRepoError
    info = _fetch_repo(run, repo, commits)
    info.added_by_user = True
    return info


def _new_import(client: GitHubClient, username: str, repos: int) -> _Import:
    return _Import(
        client,
        username.lower(),
        checks_left=repos * MAX_CODE_FILES if client.has_token else MAX_CHECKS_PER_IMPORT,
        checks_per_repo=MAX_CODE_FILES if client.has_token else MAX_CHECKS_PER_REPO,
        repos_left=0,
    )


def _fetch_repo(
    run: _Import, repo: dict[str, Any], commits: list[dict[str, Any]] | None = None
) -> RepoInfo:
    """`commits`: the user's latest ones, when they were already asked for."""
    full_name: str = repo["full_name"]
    languages: dict[str, int] = run.client.get(f"/repos/{full_name}/languages") or {}
    info = RepoInfo(
        full_name=full_name,
        owner=repo["owner"]["login"],
        html_url=repo["html_url"],
        description=repo.get("description"),
        is_fork=repo["fork"],
        is_archived=repo.get("archived", False),
        default_branch=repo.get("default_branch"),
        pushed_at=repo.get("pushed_at"),
        topics=repo.get("topics", []),
        languages=languages,
        language_shares=language_shares(languages),
    )
    if info.is_fork:
        return info

    contributors = run.client.get(
        f"/repos/{full_name}/contributors", {"per_page": MAX_CONTRIBUTORS, "anon": 1}
    )
    info.commits = _count(contributors, run.username, len(commits or []))
    has_commits = bool(commits) or _may_have_commits(contributors, run.username)
    if info.default_branch:
        tree = run.client.get(
            f"/repos/{full_name}/git/trees/{quote(info.default_branch)}", {"recursive": 1}
        )
        if tree is not None:
            info.file_list_truncated = tree.get("truncated", False)
            _read_files(run, info, info.default_branch, tree["tree"], contributors, has_commits)
            if commits is None and has_commits:
                commits = _user_commits(run, full_name, {"per_page": MAX_COMMITS_READ})
            info.ai_credit = _ai_credit(commits or [])
    return info


def _read_files(
    run: _Import,
    info: RepoInfo,
    branch: str,
    tree: list[dict[str, Any]],
    contributors: list[dict[str, Any]] | None,
    has_commits: bool,
) -> None:
    readme = readme_path(tree)
    if readme is None and info.file_list_truncated:
        readme = "README.md"  # the list was cut before it: try the usual name
    if readme is not None:
        info.readme = _download(run, info.full_name, branch, readme)
    for path in dependency_paths(tree):
        file = _download(run, info.full_name, branch, path)
        if file is not None:
            info.dependency_files.append(file)

    chosen = choose_code_files(tree, info.languages)
    for code, authored in _authorship(run, info.full_name, chosen, contributors, has_commits):
        raw = _raw(run, info.full_name, branch, code.path)
        file = _code_file(code, raw, authored) if raw is not None else None
        if file is not None:
            info.code_files.append(file)

    if contributors is None or _has_anonymous(contributors) or info.file_list_truncated:
        # Commits linked to no account may be the user's own, in any file.
        info.unread_languages = sorted(info.languages)
    elif not has_commits:
        info.unread_languages = []  # no file is the user's, read or not
    else:
        read = {file.path for file in info.code_files}
        info.unread_languages = unread_languages(tree, info.languages, read)


def _code_file(chosen: ChosenFile, raw: RawFile, authored: bool | None) -> CodeFile | None:
    """None when there is no hand-written code in it."""
    language, text = chosen.language, raw.text.replace("\x00", "")
    if language == NOTEBOOK:
        notebook = None if raw.truncated else notebook_code(text)
        if notebook is None:
            return None
        language, text = notebook.language, notebook.source
    if looks_generated(text):
        return None
    content = cut_at_a_line(text, MAX_CODE_CHARS)
    return CodeFile(
        path=chosen.path,
        content=content,
        truncated=raw.truncated or len(content) < len(text),
        language=language,
        authored=authored,
    )


def _raw(run: _Import, full_name: str, branch: str, path: str) -> RawFile | None:
    """None when it isn't there or can't be read now (see "Failures" above)."""
    try:
        return run.client.get_raw(full_name, branch, path)
    except GitHubError as error:
        run.failed_downloads += 1
        logger.warning("a repo file could not be downloaded: %s", error.code)
        if run.failed_downloads >= MAX_FAILED_DOWNLOADS:
            raise
        return None


def _download(run: _Import, full_name: str, branch: str, path: str) -> RepoFile | None:
    raw = _raw(run, full_name, branch, path)
    if raw is None:
        return None
    text = raw.text.replace("\x00", "")
    return RepoFile(
        path=path,
        content=text[:MAX_FILE_CHARS],
        truncated=raw.truncated or len(text) > MAX_FILE_CHARS,
    )


def _people(contributors: list[dict[str, Any]]) -> set[str]:
    """Their logins in lower case, without bots and commits linked to no account."""
    return {p["login"].lower() for p in contributors if p.get("login") and not _is_bot(p)}


def _is_bot(person: dict[str, Any]) -> bool:
    name = person.get("login") or person.get("name") or ""  # anonymous ones have a name only
    return person.get("type") == "Bot" or name.lower().endswith("[bot]")


def _has_anonymous(contributors: list[dict[str, Any]]) -> bool:
    """Someone's commits are linked to no account: a teammate's, or the user's own."""
    return any(not p.get("login") and not _is_bot(p) for p in contributors)


def _count(contributors: list[dict[str, Any]] | None, username: str, commits_seen: int) -> Commits:
    """From the contributor list. A user missing from it (over 100 people, or a list some
    hours old) counts with the commits we saw. No list: 0 of 0."""
    if not contributors:
        return Commits(by_user=0, total=0)
    counts = {True: 0, False: 0}
    for person in contributors:
        if not _is_bot(person):
            is_user = (person.get("login") or "").lower() == username  # null: anonymous
            counts[is_user] += person["contributions"]
    by_user = max(counts[True], commits_seen)
    return Commits(by_user=by_user, total=by_user + counts[False])


def _may_have_commits(contributors: list[dict[str, Any]] | None, username: str) -> bool:
    """False only when the list is complete and the user isn't in it."""
    if contributors is None or len(contributors) >= MAX_CONTRIBUTORS:
        return True
    return username in _people(contributors)


def _authorship(
    run: _Import,
    full_name: str,
    files: list[ChosenFile],
    contributors: list[dict[str, Any]] | None,
    has_commits: bool,
) -> list[tuple[ChosenFile, bool | None]]:
    """Each file with `authored` (evidence model 3.2b). In a repo with several contributors
    GitHub is asked file by file; the files we may not ask about are **left out**: kept as
    None they would count as the owner's own work. Anonymous contributors count as others:
    a file the user only changed in unlinked commits is then `False`."""
    if contributors is not None:
        people = _people(contributors)
        if not people and not has_commits:
            return [(file, None) for file in files]  # no commit is linked to an account
        if people == {run.username} and not _has_anonymous(contributors):
            return [(file, True) for file in files]
        if not has_commits:
            return [(file, False) for file in files]
    checked: list[tuple[ChosenFile, bool | None]] = []
    may_ask = min(run.checks_per_repo, max(run.checks_left - run.repos_left, 1), run.checks_left)
    for file in files[:may_ask]:
        run.checks_left -= 1
        commits = _user_commits(run, full_name, {"path": file.path, "per_page": 1})
        if commits is None:
            break  # the other searches in this repo would fail too, slowly
        checked.append((file, bool(commits)))
    return checked


def _user_commits(
    run: _Import, full_name: str, query: dict[str, str | int]
) -> list[dict[str, Any]] | None:
    """The user's commits, or None when GitHub couldn't search them."""
    try:
        found = run.client.get(f"/repos/{full_name}/commits", {"author": run.username, **query})
    except GitHubUnavailableError:
        logger.warning("GitHub could not search the user's commits in a repo")
        return None
    return found or []


def _ai_credit(commits: list[dict[str, Any]]) -> AiCredit | None:
    if not commits:
        return None
    credits = [credited_tools(commit["commit"]["message"]) for commit in commits]
    return AiCredit(
        commits_checked=len(credits),
        commits_credited=sum(1 for tools in credits if tools),
        tools=sorted(set().union(*credits)),
    )


def cut_at_a_line(text: str, limit: int) -> str:
    """At most `limit` characters, ending with a whole line (if there is one)."""
    if len(text) <= limit:
        return text
    end = text.rfind("\n", 0, limit) + 1
    return text[: end or limit]


def readme_path(tree: list[dict[str, Any]]) -> str | None:
    """The README GitHub shows on the repo's page."""
    found = []
    for entry in tree:
        path = PurePosixPath(entry["path"])
        folder, name, kind = str(path.parent).lower(), path.name.lower(), path.suffix.lower()
        is_file = entry.get("type") == "blob" and entry.get("mode") != "120000"  # not a link
        if not is_file or folder not in README_FOLDERS or name.split(".")[0] != "readme":
            continue
        if kind in README_TYPES:
            order = (README_FOLDERS.index(folder), name.count("."), README_TYPES.index(kind))
            found.append((order, entry["path"]))
    return min(found)[1] if found else None


def language_shares(languages: dict[str, int]) -> dict[str, float]:
    total = sum(languages.values())
    if not total:
        return {}
    return {name: round(100 * size / total, 1) for name, size in languages.items()}


def dependency_paths(tree: list[dict[str, Any]]) -> list[str]:
    """Paths of dependency files, shallowest first, skipping installed/generated code."""
    found = []
    for entry in tree:
        path = PurePosixPath(entry["path"])
        if entry.get("type") != "blob" or path.name not in DEPENDENCY_FILES:
            continue
        if any(folder in SKIPPED_FOLDERS for folder in path.parts[:-1]):
            continue
        found.append(entry["path"])
    found.sort(key=lambda p: (p.count("/"), p))
    return found[:MAX_DEPENDENCY_FILES]
