"""Sharing your profile with verified employers (M14.2, D-025, docs/design/sharing.md).

GET /profile/sharing → 200 {level, consented_at, text_changed}. `level`: hidden (the
                       default) / skills / skills_with_evidence. `text_changed`: they
                       agreed to an older text; until they agree again (PUT), what the
                       new one adds isn't shared (M18.11)
PUT /profile/sharing → 200 the same. Body: `{"level", "consent"}`. A level above hidden
                       needs `"consent": true`, sent after the student read the consent
                       text (locale keys `sharing.*`); hidden withdraws the consent.
                       Takes effect at once on the recruiter side.
GET /profile/sharing/views → 200 [{organization, listed, viewed, last_at}]: who looked
                       at the profile in the last 12 months, latest first (M14.7).

Errors: 422 `sharing_consent_required`. The service: app/services/sharing.py.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.db.values import SharingLevel
from app.services import sharing
from app.services.sharing import ProfileViews, SharingView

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


@router.get("/views")
def get_views(user: CurrentUser, session: DbSession) -> list[ProfileViews]:
    return sharing.profile_views(session, user)
