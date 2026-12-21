"""Contact requests (M14.5, D-025, docs/design/sharing.md §5): an organization asks a
student, known to it only by candidate code, to get in touch.

- `status`: pending, accepted, declined, withdrawn (the student took back an accepted
  contact), cancelled (the student stopped sharing). A pending request past `expires_at`
  counts as expired. The organization sees the student's name and email only while
  `accepted`, and GitHub only if `share_github`.
- Deleting the organization or the student deletes the request; the sender's account
  leaving only blanks `sender_id`.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, uuid_pk
from app.db.values import ContactStatus


class ContactRequest(Base):
    __tablename__ = "contact_requests"
    __table_args__ = (one_of("status", ContactStatus),)

    id: Mapped[uuid_pk]
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    sender_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    message: Mapped[str] = mapped_column(Text)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    share_github: Mapped[bool] = mapped_column(default=False, server_default="false")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[created_at]
