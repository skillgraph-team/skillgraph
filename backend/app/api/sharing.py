"""Sharing your profile with verified employers (M14.2, D-025, docs/design/sharing.md).

GET /profile/sharing → 200 {level, consented_at}. `level`: hidden (the default) /
                       skills / skills_with_evidence
PUT /profile/sharing → 200 the same. Body: `{"level", "consent"}`. A level above hidden
                       needs `"consent": true`, sent after the student read the consent
                       text (locale keys `sharing.*`); hidden withdraws the consent.
                       Takes effect at once on the recruiter side.

Errors: 422 `sharing_consent_required`. The service: app/services/sharing.py.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.db.values import SharingLevel
from app.services import sharing
from app.services.sharing import SharingView

router = APIRouter(prefix="/profile/sharing", tags=["profile"])


class SharingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: SharingLevel
    consent: bool = False


@router.get("")
def get_sharing(user: CurrentUser, session: DbSession) -> SharingView:
    return sharing.get_sharing(session, user)


@router.put("")
def set_sharing(body: SharingIn, user: CurrentUser, session: DbSession) -> SharingView:
    try:
        view = sharing.set_sharing(session, user, body.level, consent=body.consent)
    except sharing.SharingConsentRequiredError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"code": error.code}
        ) from None
    session.commit()
    return view
