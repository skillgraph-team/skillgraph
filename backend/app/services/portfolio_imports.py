"""Portfolio website import (M12.4, D-043): read a user's portfolio site and keep it as
one `sources` row of kind `portfolio`. How the site is read: app/ingestion/portfolio_pages.py
(safe fetching, robots.txt, at most a few pages).

The source row:
- `title`: the home page's title, or the site's name when it has none;
- `text`: every section's heading and text, one per line (for the agents, M12.9);
- `language`: detected from that text;
- `details`: `{"url": <address given>, "pages": [{"url", "title", "sections":
  [{"heading", "text"}]}]}`, which the portfolio finder reads (app/services/portfolio_evidence.py).

One portfolio per user: importing again (the same or another address) updates the same
row, so its id stays. Nothing is saved if the site can't be read: the error is raised
first. Consent works like GitHub's (M3.9): the import refuses until the user agreed
(`profiles.portfolio_consent_at`); withdrawing deletes the portfolio source and its
evidence. After an import or a withdrawal, skills are recomputed (`recompute_skills`).
Flushes but never commits.
"""

from dataclasses import asdict
from datetime import UTC, datetime
from urllib.parse import urlsplit

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Profile, Source, User
from app.db.values import ProfileChangeCause
from app.ingestion.language import detect_language
from app.ingestion.portfolio_pages import read_portfolio
from app.ingestion.safe_fetch import SafeFetcher
from app.services.profiles import get_or_create_profile
from app.services.skill_profile import recompute_skills

TITLE_MAX_CHARS = 200


class PortfolioConsentRequiredError(Exception):
    """The user hasn't agreed that we read their portfolio website."""

    code = "portfolio_consent_required"


def import_portfolio(
    session: Session,
    user: User,
    url: str,
    *,
    fetcher: SafeFetcher,
    cause: ProfileChangeCause = "new_source",
) -> Source:
    profile = get_or_create_profile(session, user)
    if profile.portfolio_consent_at is None:
        raise PortfolioConsentRequiredError  # checked before fetching anything
    pages = read_portfolio(url, fetcher)  # may raise; nothing saved yet

    text = "\n".join(
        line for page in pages for s in page.sections for line in (s.heading, s.text) if line
    )
    source = session.scalar(
        select(Source).where(Source.user_id == user.id, Source.kind == "portfolio")
    )
    if source is None:
        source = Source(user_id=user.id, kind="portfolio")
        session.add(source)
    source.title = (pages[0].title or urlsplit(pages[0].url).hostname or url)[:TITLE_MAX_CHARS]
    source.text = text
    source.language = detect_language(text) if text.strip() else "other"
    source.details = {
        "url": url,
        "pages": [
            {"url": p.url, "title": p.title, "sections": [asdict(s) for s in p.sections]}
            for p in pages
        ],
    }
    session.flush()
    recompute_skills(session, user, cause=cause)
    return source


def give_consent(session: Session, user: User) -> Profile:
    """Record that the user agrees. Agreeing again keeps the first time."""
    profile = get_or_create_profile(session, user)
    if profile.portfolio_consent_at is None:
        profile.portfolio_consent_at = datetime.now(UTC)
        session.flush()
    return profile


def withdraw_consent(session: Session, user: User) -> None:
    profile = get_or_create_profile(session, user)
    session.execute(delete(Source).where(Source.user_id == user.id, Source.kind == "portfolio"))
    profile.portfolio_consent_at = None
    session.flush()
    session.expire_all()  # sources loaded before the delete must not be reused
    recompute_skills(session, user)
