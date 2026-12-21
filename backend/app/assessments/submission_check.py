"""Reads a practical task's result from GitHub, without running any code (M11.6, D-021).
The rules come from the M11.2 spike (docs/spikes/code-execution.md):

1. The repo must belong to the GitHub account on the student's profile.
2. The latest commit on its default branch is the one checked.
3. Every file except the ones the student writes must have the template's content (git
   blob hashes, LF or CRLF line endings both accepted, T-353). A changed test, a changed
   workflow or an extra file (a `conftest.py` that rewrites results) → `files_changed`.
4. A Python solution may not import modules that could tamper with the test run (the
   task's `forbidden_imports`) or reach `__import__`, `exec`, `eval` or the
   `builtins` module in any way → `forbidden_code`. A student file GitHub won't send
   (over 1 MB) counts as forbidden: code we can't read isn't accepted.
5. The run of our workflow for exactly that commit decides: none yet → `waiting`; not
   finished → `checking`; started after the deadline → `submitted_late` (GitHub's clock,
   not the commit date a student can set); success → `passed`; else `tests_failed`.

`check_submission(github, task, repo, github_username, deadline)` returns a
`CheckResult`; it never raises for a student's mistake (that's a result), only GitHub's
own errors (rate limit, unavailable) from the client.
"""

import ast
import base64
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.assessments.practical import WORKFLOW, Task, template_hashes
from app.ingestion.github_client import GitHubClient

CheckState = Literal["waiting", "checking", "passed", "failed"]
FORBIDDEN_CALLS = frozenset({"__import__", "exec", "eval"})
FORBIDDEN_MODULES = frozenset({"builtins", "__builtins__", "importlib"})


class CheckResult(BaseModel):
    state: CheckState
    reason: str | None = None
    """Why it isn't a pass: `repo_not_found`, `wrong_owner`, `tree_too_large`,
    `files_changed`, `forbidden_code`, `submitted_late`, `tests_failed`; or, while
    waiting/checking, `no_run_yet` / GitHub's run status."""
    commit: str | None = None
    run_url: str | None = None
    files: list[str] = []
    """For `files_changed` / `forbidden_code`: which files."""


def check_submission(
    github: GitHubClient, task: Task, repo: str, github_username: str, deadline: datetime
) -> CheckResult:
    info = github.get(f"/repos/{repo}")
    if info is None:
        return CheckResult(state="failed", reason="repo_not_found")
    if str(info["owner"]["login"]).lower() != github_username.lower():
        return CheckResult(state="failed", reason="wrong_owner")

    commit = github.get(f"/repos/{repo}/commits/{info['default_branch']}")
    if commit is None:  # an empty repository: nothing pushed yet
        return CheckResult(state="waiting", reason="no_run_yet")
    sha = commit["sha"]
    tree = github.get(
        f"/repos/{repo}/git/trees/{commit['commit']['tree']['sha']}", params={"recursive": 1}
    )
    if tree is None:
        return CheckResult(state="waiting", reason="no_run_yet", commit=sha)
    if tree.get("truncated"):
        return CheckResult(state="failed", reason="tree_too_large", commit=sha)
    files = {item["path"]: item["sha"] for item in tree["tree"] if item["type"] == "blob"}
    changed = changed_files(task, files)
    if changed:
        return CheckResult(state="failed", reason="files_changed", commit=sha, files=changed)

    tampering = [
        path
        for path in task.student_files
        if path.endswith(".py") and path in files and _forbidden(github, repo, path, sha, task)
    ]
    if tampering:
        return CheckResult(state="failed", reason="forbidden_code", commit=sha, files=tampering)

    runs = github.get(f"/repos/{repo}/actions/runs", params={"head_sha": sha, "per_page": 20})
    ours = [r for r in (runs or {}).get("workflow_runs", []) if r["path"] == WORKFLOW]
    if not ours:
        return CheckResult(state="waiting", reason="no_run_yet", commit=sha)
    run = max(ours, key=lambda r: r.get("run_started_at") or "")
    found = {"commit": sha, "run_url": run.get("html_url")}
    if run["status"] != "completed":
        return CheckResult(state="checking", reason=str(run["status"]), **found)
    started = run.get("run_started_at")
    if started and datetime.fromisoformat(started.replace("Z", "+00:00")) > deadline:
        return CheckResult(state="failed", reason="submitted_late", **found)
    if run["conclusion"] == "success":
        return CheckResult(state="passed", **found)
    return CheckResult(state="failed", reason="tests_failed", **found)


def changed_files(task: Task, files: dict[str, str]) -> list[str]:
    """Files that differ from the template, other than the student's own."""
    template = template_hashes(task.id)
    paths = (set(template) | set(files)) - set(task.student_files)
    return sorted(p for p in paths if files.get(p) not in template.get(p, frozenset()))


def _forbidden(github: GitHubClient, repo: str, path: str, sha: str, task: Task) -> bool:
    content = github.get(f"/repos/{repo}/contents/{path}", params={"ref": sha})
    if not content:
        return False
    if content.get("encoding") != "base64" or "content" not in content:
        return True  # GitHub doesn't send files over 1 MB: unreadable code isn't accepted
    source = base64.b64decode(content["content"]).decode("utf-8", errors="replace")
    return uses_forbidden(source, set(task.forbidden_imports))


def uses_forbidden(source: str, modules: set[str]) -> bool:
    """True if the code imports one of `modules` (or a submodule), or reaches __import__,
    exec, eval or the `builtins` module by any name: a call (`eval(...)`,
    `builtins.eval(...)`), an attribute (`__builtins__.exec`), a name passed around
    (`f = eval`) or a string given to `getattr` (`getattr(__builtins__, "eval")`).
    Code that doesn't parse is left to the tests (they'll fail)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        if any(name.split(".")[0] in modules | FORBIDDEN_MODULES for name in names):
            return True
        if _forbidden_name(node):
            return True
    return False


def _forbidden_name(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id in FORBIDDEN_CALLS or node.id in FORBIDDEN_MODULES
    if isinstance(node, ast.Attribute):
        return node.attr in FORBIDDEN_CALLS
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value in FORBIDDEN_CALLS  # getattr(x, "eval"), globals()["exec"]
    return False
