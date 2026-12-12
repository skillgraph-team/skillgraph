"""Showing your self-test attempts to organizations that confirm skills (M11.12, D-040).

GET /profile/attempts-sharing → 200 {consented_at}: null means never shown
PUT /profile/attempts-sharing → 200 the same. Body: `{"consent": true | false}`

Only organizations confirming one of your skills (and only ones you share your profile
with, M14.2) can then see your finished attempts: answers and submitted repositories.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import confirmations
from app.services.confirmations import AttemptsConsent

router = APIRouter(prefix="/profile/attempts-sharing", tags=["profile"])


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent: bool


@router.get("")
def get_consent(user: CurrentUser, session: DbSession) -> AttemptsConsent:
    return confirmations.get_attempts_consent(session, user)


@router.put("")
def set_consent(body: ConsentIn, user: CurrentUser, session: DbSession) -> AttemptsConsent:
    view = confirmations.set_attempts_consent(session, user, body.consent)
    session.commit()
    return view
