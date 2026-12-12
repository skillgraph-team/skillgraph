"""One-time links sent by email (M13.9): password reset and address verification.

Only a hash of the token is stored (SHA-256), so the database alone can't be used to
reset anyone's password. A token works once (`used_at`) and until `expires_at`.
Deleting the account deletes its tokens.
"""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, user_ref, uuid_pk
from app.db.values import EmailPurpose


class EmailToken(Base):
    __tablename__ = "email_tokens"
    __table_args__ = (one_of("purpose", EmailPurpose),)

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    purpose: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[created_at]
