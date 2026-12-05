"""Read a practical task's result from GitHub, without running any code (M11.2 spike, D-021).

The student's repo was created from the task's template repo. GitHub Actions ran the
tests on GitHub's machines when they pushed. This script only reads, through GitHub's
public REST API:

1. the repo: it must belong to the GitHub account on the student's profile;
2. the latest commit on the default branch, and its file tree (git blob hashes);
3. the template's file tree: every file must be identical to the template's, except the
   files the student is meant to write (`solution.py`). A changed test, a changed workflow
   or an extra file (e.g. a `conftest.py` that rewrites test results) fails the check;
4. the run of `.github/workflows/skillgraph-check.yml` for exactly that commit: waiting,
   checking, passed (conclusion `success`) or failed.

Usage (stdlib only, no install):
    python spikes/code_execution/read_result.py OWNER/REPO --student LOGIN \
        --template OWNER/TEMPLATE [--record DIR]

`GITHUB_TOKEN` in the environment is used if set (5,000 requests an hour instead of 60).
`--record DIR` saves every API answer as JSON, for tests on recorded responses (M11.6).
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API = "https://api.github.com"
WORKFLOW = ".github/workflows/skillgraph-check.yml"
STUDENT_FILES = {"solution.py"}  # the only files a submission may change or add


def get(path: str, record: Path | None) -> Any:
    request = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=20) as response:
        body = json.load(response)
    if record is not None:
        record.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", path.strip("/")) + ".json"
        (record / name).write_text(json.dumps(body, indent=2), encoding="utf-8")
    return body


def tree(repo: str, ref: str, record: Path | None) -> tuple[str, dict[str, str]]:
    """(commit sha, {path: blob sha}) of the latest commit on `ref`."""
    commit = get(f"/repos/{repo}/commits/{ref}", record)
    files = get(f"/repos/{repo}/git/trees/{commit['commit']['tree']['sha']}?recursive=1", record)
    if files.get("truncated"):
        raise SystemExit("tree too large to compare")
    blobs = {item["path"]: item["sha"] for item in files["tree"] if item["type"] == "blob"}
    return commit["sha"], blobs


def changed_files(template: dict[str, str], submission: dict[str, str]) -> list[str]:
    """Files that differ from the template, other than the ones the student writes."""
    paths = set(template) | set(submission)
    return sorted(
        p for p in paths if p not in STUDENT_FILES and template.get(p) != submission.get(p)
    )


def check(repo: str, student: str, template_repo: str, record: Path | None) -> dict[str, Any]:
    info = get(f"/repos/{repo}", record)
    if info["owner"]["login"].lower() != student.lower():
        return {"state": "failed", "reason": "wrong_owner", "owner": info["owner"]["login"]}

    template_info = get(f"/repos/{template_repo}", record)
    _, template_files = tree(template_repo, template_info["default_branch"], record)
    sha, files = tree(repo, info["default_branch"], record)
    changed = changed_files(template_files, files)
    if changed:
        return {"state": "failed", "reason": "files_changed", "files": changed, "commit": sha}

    runs = get(f"/repos/{repo}/actions/runs?head_sha={sha}&per_page=20", record)
    ours = [run for run in runs["workflow_runs"] if run["path"] == WORKFLOW]
    if not ours:
        return {"state": "waiting", "reason": "no_run_yet", "commit": sha}
    run = max(ours, key=lambda r: r["run_started_at"] or "")
    result: dict[str, Any] = {"commit": sha, "run_id": run["id"], "run_url": run["html_url"]}
    if run["status"] != "completed":
        return {"state": "checking", "reason": run["status"], **result}
    if run["conclusion"] == "success":
        return {"state": "passed", "reason": None, **result}
    return {"state": "failed", "reason": f"tests_{run['conclusion']}", **result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", help="OWNER/REPO of the student's submission")
    parser.add_argument("--student", required=True, help="GitHub login on the student's profile")
    parser.add_argument("--template", required=True, help="OWNER/REPO of the task template")
    parser.add_argument("--record", type=Path, help="save every API answer in this folder")
    args = parser.parse_args()
    try:
        result = check(args.repo, args.student, args.template, args.record)
    except urllib.error.HTTPError as error:
        result = {"state": "error", "reason": f"github_http_{error.code}"}
    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
