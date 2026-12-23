"""Whether a user's consent lets us read GitHub (M3.9, M18.4). The only place that decides.

A consent covers the text the user saw. When the text changes in what it allows, set
`GITHUB_CONSENT_TEXT_DATE` to the time the new one goes live: a consent given before it
(`profiles.github_consent_at`) counts as none, and the user is asked again. What they
imported stays until they decide, and they can always withdraw.

    if not has_github_consent(profile): raise GitHubConsentRequiredError
    select(Profile).where(github_consent_given())      # the same rule, in SQL
"""

from datetime import UTC, datetime

from sqlalchemy import ColumnElement

from app.db.models import Profile, User

GITHUB_CONSENT_TEXT_DATE = datetime(2026, 12, 23, 20, 32, tzinfo=UTC)
"""M18.4: code files, commit messages, team repos, excerpts sent to the AI model. When it
was pushed: whoever agreed earlier that day saw the old text."""


class GitHubConsentRequiredError(Exception):
    """The user hasn't agreed to their GitHub data being imported (or to an old text)."""

    code = "github_consent_required"


def has_github_consent(profile: Profile) -> bool:
    given = profile.github_consent_at
    return given is not None and given >= GITHUB_CONSENT_TEXT_DATE


def github_consent_given() -> ColumnElement[bool]:
    return Profile.github_consent_at >= GITHUB_CONSENT_TEXT_DATE


def github_data_since(profile: Profile, user: User) -> datetime | None:
    """From when on the user's agent runs may hold GitHub data; None: they can't.

    Agreeing again replaces the first date, so an account older than the text may have had
    GitHub data before its present consent: then it's the account's whole life."""
    if profile.github_consent_at is None:
        return None
    if user.created_at < GITHUB_CONSENT_TEXT_DATE:
        return user.created_at
    return profile.github_consent_at
