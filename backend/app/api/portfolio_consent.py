"""Consent to reading a portfolio website (M12.4), like GitHub's (M3.9). The import
(`POST /sources/portfolio`) answers 403 `portfolio_consent_required` until the user agrees.

GET    /profile/portfolio-consent → 200 {consented_at}
PUT    /profile/portfolio-consent → 200 the same; records the time (agreeing again keeps
                                    the first time)
DELETE /profile/portfolio-consent → 204; withdraws consent and deletes the portfolio
                                    source and its evidence

The frontend (M12.8) shows what is read (the public pages of the site, a few at most) and
how to take it back before calling PUT. The service: app/services/portfolio_imports.py.
"""

from datetime import datetime

from fastapi import APIRouter, status
from pydantic import BaseModel

from app.api.current_user import CurrentUser
from app.db.models import Profile
from app.db.session import DbSession
from app.services import portfolio_imports
from app.services.profiles import get_or_create_profile

router = APIRouter(prefix="/profile/portfolio-consent", tags=["profile"])


class PortfolioConsentOut(BaseModel):
    consented_at: datetime | None


def _out(profile: Profile) -> PortfolioConsentOut:
    return PortfolioConsentOut(consented_at=profile.portfolio_consent_at)


@router.get("")
def get_consent(user: CurrentUser, session: DbSession) -> PortfolioConsentOut:
    profile = get_or_create_profile(session, user)
    session.commit()
    return _out(profile)


@router.put("")
def give_consent(user: CurrentUser, session: DbSession) -> PortfolioConsentOut:
    profile = portfolio_imports.give_consent(session, user)
    session.commit()
    return _out(profile)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_consent(user: CurrentUser, session: DbSession) -> None:
    portfolio_imports.withdraw_consent(session, user)
    session.commit()
