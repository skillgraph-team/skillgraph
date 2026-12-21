"""Notifications (M13.10): a strong match with a new posting (`new_match`, one per student
and posting), or a contact request from an organization (`contact_request`, M14.5).

Deleting the account or the posting deletes them. `read_at` is set when the student
opens or marks them; `emailed_at` when a weekly digest listed it, so it's never listed
twice.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, user_ref, uuid_pk
from app.db.values import NotificationKind


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id"),
        one_of("kind", NotificationKind),
    )

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    kind: Mapped[str] = mapped_column(String(20), default="new_match", server_default="new_match")
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), index=True
    )
    contact_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("contact_requests.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str | None] = mapped_column(String(20))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[created_at]
