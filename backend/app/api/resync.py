"""The weekly re-sync switch (M12.6, D-044). The job: app/jobs/resync.py.

GET /profile/resync → 200 {"enabled": true}
PUT /profile/resync {"enabled": false} → 200 the same; off: the weekly job skips this user.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services.profiles import get_or_create_profile

router = APIRouter(prefix="/profile/resync", tags=["profile"])


class ResyncSetting(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


@router.get("")
def get_setting(user: CurrentUser, session: DbSession) -> ResyncSetting:
    profile = get_or_create_profile(session, user)
    session.commit()
    return ResyncSetting(enabled=profile.resync_enabled)


@router.put("")
def set_setting(body: ResyncSetting, user: CurrentUser, session: DbSession) -> ResyncSetting:
    profile = get_or_create_profile(session, user)
    profile.resync_enabled = body.enabled
    session.commit()
    return ResyncSetting(enabled=profile.resync_enabled)
