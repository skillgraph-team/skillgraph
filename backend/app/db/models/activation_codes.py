"""Activation codes (M16.3, D-028): how premium is granted while payment happens outside
the app. A platform admin creates codes; a student or an organization admin redeems one.

- `ActivationCode`: `code` (e.g. `SG-7KQ2-M9XD`), `audience` (student / organization),
  `days` of premium per redemption, `max_uses`, optional `valid_until`.
- `ActivationRedemption`: one use, by a user or an organization (exactly one of the two);
  the same account can't use the same code twice. Uses are counted from these rows.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, uuid_pk
from app.db.values import CodeAudience


class ActivationCode(Base):
    __tablename__ = "activation_codes"
    __table_args__ = (
        one_of("audience", CodeAudience),
        CheckConstraint("days > 0 AND max_uses > 0", name="positive"),
    )

    id: Mapped[uuid_pk]
    code: Mapped[str] = mapped_column(String(20), unique=True)
    audience: Mapped[str] = mapped_column(String(20))
    days: Mapped[int]
    max_uses: Mapped[int]
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[created_at]


class ActivationRedemption(Base):
    __tablename__ = "activation_redemptions"
    __table_args__ = (
        CheckConstraint("(user_id IS NULL) <> (organization_id IS NULL)", name="one_account"),
        UniqueConstraint("code_id", "user_id"),
        UniqueConstraint("code_id", "organization_id"),
    )

    id: Mapped[uuid_pk]
    code_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activation_codes.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[created_at]
