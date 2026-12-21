"""Notifications (M13.10). The rules: app/services/notifications.py.

GET  /notifications              → 200 {items: [{id, opportunity_id, title, organization,
                                   category, read, created_at}] (newest 50), unread}
POST /notifications/read         → 204. Body: `{"ids": [...]}`, or `{}` for all
GET  /notifications/preferences  → 200 {match_alerts, weekly_digest}
PUT  /notifications/preferences  → 200 the same. Body: both booleans
POST /notifications/unsubscribe  → 204, no login needed (the digest's link). Body:
                                   `{"token"}`; 400 `invalid_or_expired_link`
"""

import uuid

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import notifications
from app.services.notifications import NotificationList, Preferences

router = APIRouter(prefix="/notifications", tags=["notifications"])


class ReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[uuid.UUID] | None = Field(default=None, max_length=200)


class UnsubscribeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=100)


@router.get("")
def list_notifications(user: CurrentUser, session: DbSession) -> NotificationList:
    return notifications.list_notifications(session, user)


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(body: ReadIn, user: CurrentUser, session: DbSession) -> Response:
    notifications.mark_read(session, user, body.ids)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/preferences")
def get_preferences(user: CurrentUser, session: DbSession) -> Preferences:
    preferences = notifications.get_preferences(session, user)
    session.commit()  # a profile row may have been created
    return preferences


@router.put("/preferences")
def set_preferences(body: Preferences, user: CurrentUser, session: DbSession) -> Preferences:
    preferences = notifications.set_preferences(session, user, body)
    session.commit()
    return preferences


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(body: UnsubscribeIn, session: DbSession) -> Response:
    try:
        notifications.unsubscribe(session, body.token)
    except notifications.InvalidUnsubscribeError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail={"code": error.code}) from None
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
