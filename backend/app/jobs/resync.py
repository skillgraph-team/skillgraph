"""The weekly re-sync (M12.6, D-044), run by the GitHub Actions workflow
`.github/workflows/resync.yml` (the free host sleeps, so it can't schedule itself):

    cd backend && uv run python -m app.jobs.resync [--pace 30] [--max-agent-runs 20]

For each eligible user (app/services/resync.py), one at a time, `--pace` seconds apart so
GitHub's and the model's free limits aren't hit:
1. Note who last built the profile (rules or agents), then re-import their GitHub and
   portfolio, inside a savepoint: a failure rolls back that user only and is reported.
2. Rules-built profile: rebuild with the rules at once, and commit.
   Agent-built profile: commit the imports, then start a `build_profile` agent run, but
   only if a source changed since the agents' last build (T-448), and at most
   `--max-agent-runs` per week. Over the cap the user waits for next week; the profile is
   never rebuilt by the rules instead (D-044).
Prints a summary. Exit code 0 even when some users failed (they're listed).
"""

import argparse
import logging
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import httpx
from sqlalchemy.orm import Session

from app.db.models import User
from app.ingestion.github_client import GitHubClient
from app.ingestion.safe_fetch import TIMEOUT_SECONDS, SafeFetcher
from app.services.repo_reading import mark_repos_read
from app.services.resync import (
    ResyncFailedError,
    Sources,
    built_by_agents,
    changed_since_agent_build,
    eligible_users,
    resync_user,
)
from app.services.skill_profile import build_profile

logger = logging.getLogger(__name__)

PACE_SECONDS = 30.0
MAX_AGENT_RUNS = 20


@dataclass(frozen=True)
class ResyncDeps:
    github: GitHubClient
    fetcher: SafeFetcher
    max_repos: int
    start_agent_run: Callable[[User], None]
    """Starts the user's `build_profile` agent run and waits for it to end."""
    sleep: Callable[[float], None] = time.sleep


@dataclass
class Report:
    resynced: list[uuid.UUID] = field(default_factory=list)
    failed: dict[uuid.UUID, str] = field(default_factory=dict)
    waiting: list[uuid.UUID] = field(default_factory=list)
    """Agent-built profiles over this week's cap: re-imported, rebuilt next week."""
    unchanged: list[uuid.UUID] = field(default_factory=list)
    """Agent-built profiles with nothing new to judge: re-imported, no agent run."""


def run(
    session: Session,
    deps: ResyncDeps,
    *,
    pace: float = PACE_SECONDS,
    max_agent_runs: int = MAX_AGENT_RUNS,
) -> Report:
    report = Report()
    sources = Sources(github=deps.github, fetcher=deps.fetcher, max_repos=deps.max_repos)
    agent_runs = 0
    for n, user_id in enumerate([user.id for user in eligible_users(session)]):
        if n:
            deps.sleep(pace)
        user = session.get(User, user_id)
        if user is None:
            continue  # the account was deleted since the job started
        agents = built_by_agents(session, user_id)
        try:
            with session.begin_nested():
                resync_user(session, user, sources)
                if not agents:
                    build_profile(session, user, cause="resync")
        except ResyncFailedError as error:
            report.failed[user_id] = error.code
            continue
        except Exception:
            logger.exception("re-sync of user %s crashed", user_id)
            report.failed[user_id] = "resync_crashed"
            continue
        session.commit()
        if session.get(User, user_id) is None:
            continue  # deleted while GitHub answered
        report.resynced.append(user_id)
        if not agents:
            continue
        if not changed_since_agent_build(session, user_id):
            mark_repos_read(session, user_id)  # the import removed the build's marks
            session.commit()
            report.unchanged.append(user_id)
        elif agent_runs < max_agent_runs:
            agent_runs += 1
            try:  # one failed start (e.g. the account was just deleted) stops nobody else
                deps.start_agent_run(user)
            except Exception:
                logger.exception("agent rebuild of user %s didn't start", user_id)
                report.failed[user_id] = "agent_run_failed"
        else:
            report.waiting.append(user_id)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.jobs.resync")
    parser.add_argument("--pace", type=float, default=PACE_SECONDS)
    parser.add_argument("--max-agent-runs", type=int, default=MAX_AGENT_RUNS)
    args = parser.parse_args()

    from app.config import get_settings  # here, so --help needs no database
    from app.db.session import SessionLocal
    from app.services.background_runs import BackgroundRuns
    from app.services.workflows import WORKFLOWS

    settings = get_settings()
    token = settings.github_token.get_secret_value() if settings.github_token else None
    with (
        httpx.Client(base_url=settings.github_api_url, headers={"User-Agent": "skillgraph"}) as gh,
        httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False) as web,
        ThreadPoolExecutor(max_workers=1) as executor,
        SessionLocal() as session,
    ):
        runs = BackgroundRuns(SessionLocal, executor)

        def start_agent_run(user: User) -> None:
            run_id = runs.start(
                user_id=user.id,
                workflow=WORKFLOWS["build_profile"],
                language=user.preferred_language,  # type: ignore[arg-type]
            )
            runs.futures[run_id].result()

        deps = ResyncDeps(
            github=GitHubClient(
                gh,
                cache_dir=settings.github_cache_dir,
                cache_seconds=0,  # a weekly re-sync wants fresh answers
                token=token,
            ),
            fetcher=SafeFetcher(web),
            max_repos=settings.github_max_repos,
            start_agent_run=start_agent_run,
        )
        report = run(session, deps, pace=args.pace, max_agent_runs=args.max_agent_runs)
    print(
        f"re-synced: {len(report.resynced)}, failed: {len(report.failed)}, "
        f"nothing new for the agents: {len(report.unchanged)}, "
        f"waiting for next week's agent runs: {len(report.waiting)}"
    )
    for user_id, code in report.failed.items():
        print(f"  failed {user_id}: {code}")


if __name__ == "__main__":
    main()
