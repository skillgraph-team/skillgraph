"""The weekly re-sync of one user (M12.6, D-044): re-import their GitHub and portfolio,
then say whether the agents or the rules should rebuild the profile. The loop over users,
the pacing and the agents' weekly cap are in app/jobs/resync.py.

Who is re-synced (`eligible_users`): the switch `profiles.resync_enabled` is on, and they
gave consent for GitHub (with a username) or for a portfolio they imported. Nothing runs
for anyone else.

`resync_user` re-imports each consented source (the same services as a manual import, so
evidence ids stay where they can). A known failure (GitHub or the site down, the account
gone) raises `ResyncFailedError` with its code; the job rolls that user back and goes on.
Flushes but never commits.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, Profile, Source, User, UserSkill
from app.ingestion.github_client import GitHubClient, GitHubError
from app.ingestion.safe_fetch import FetchError, SafeFetcher
from app.services.github_consent import (
    GitHubConsentRequiredError,
    github_consent_given,
    has_github_consent,
)
from app.services.github_imports import import_github
from app.services.portfolio_imports import import_portfolio
from app.services.source_fingerprint import sources_fingerprint


class ResyncFailedError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Sources:
    github: GitHubClient
    fetcher: SafeFetcher
    max_repos: int


def eligible_users(session: Session) -> list[User]:
    has_portfolio = exists().where(Source.user_id == Profile.user_id, Source.kind == "portfolio")
    query = (
        select(User)
        .join(Profile, Profile.user_id == User.id)
        .where(
            Profile.resync_enabled.is_(True),
            or_(
                and_(github_consent_given(), Profile.github_username.is_not(None)),
                and_(Profile.portfolio_consent_at.is_not(None), has_portfolio),
            ),
        )
        .order_by(User.created_at, User.id)
    )
    return list(session.scalars(query))


def built_by_agents(session: Session, user_id: uuid.UUID) -> bool:
    """The profile was last built by the agents (some skill says `multi_agent`)."""
    query = select(UserSkill.id).where(
        UserSkill.user_id == user_id, UserSkill.produced_by == "multi_agent"
    )
    return session.scalar(query.limit(1)) is not None


def changed_since_agent_build(session: Session, user_id: uuid.UUID) -> bool:
    """Whether the agents' last finished build read other sources than there are now
    (T-448). Compared with the last build, not the last import: a user who waited because
    of the weekly cap still has changes to build."""
    last_build = session.scalars(
        select(AgentRun)
        .where(
            AgentRun.user_id == user_id,
            AgentRun.workflow == "build_profile",
            AgentRun.status == "succeeded",
        )
        .order_by(AgentRun.started_at.desc())
        .limit(1)
    ).first()
    read = (last_build.result or {}).get("sources_fingerprint") if last_build else None
    sources = session.scalars(select(Source).where(Source.user_id == user_id))
    return read != sources_fingerprint(sources)


def resync_user(session: Session, user: User, sources: Sources) -> None:
    profile = session.scalars(select(Profile).where(Profile.user_id == user.id)).one()
    if has_github_consent(profile) and profile.github_username:
        try:
            import_github(
                session,
                user,
                profile.github_username,
                client=sources.github,
                max_repos=sources.max_repos,
                cause="resync",
            )
        except GitHubConsentRequiredError:
            pass  # withdrawn just now: nothing was saved
        except GitHubError as error:
            raise ResyncFailedError(error.code) from None
    portfolio = session.scalars(
        select(Source).where(Source.user_id == user.id, Source.kind == "portfolio")
    ).first()
    if profile.portfolio_consent_at is not None and portfolio is not None:
        url = (portfolio.details or {}).get("url")
        if url:
            try:
                import_portfolio(session, user, url, fetcher=sources.fetcher, cause="resync")
            except FetchError as error:
                raise ResyncFailedError(error.code) from None
