"""Organizations, their members and the audit log (M13.2, D-023, docs/design/roles.md).

- `organizations`: an employer, university or training center. `verified_at` is empty
  until a platform admin verifies it; features that reach students' data require it.
- `memberships`: one account in one organization, as `admin` or `member`. Deleting the
  account or the organization deletes the membership.
- `audit_log`: one sensitive action. Deleting an account or an organization keeps the
  entry and blanks its id (SET NULL), so the record of what happened stays.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, user_ref, uuid_pk
from app.db.values import AuditAction, MemberRole, OrganizationKind, Plan


class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = (one_of("kind", OrganizationKind), one_of("plan", Plan))

    id: Mapped[uuid_pk]
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    plan: Mapped[str] = mapped_column(String(10), server_default="free")
    """`free` or `premium` (M16.1, D-027)."""
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """When premium from an activation code ends (M16.3)."""
    created_at: Mapped[created_at]


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (one_of("role", MemberRole), UniqueConstraint("user_id", "organization_id"))

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[created_at]


class AuditEntry(Base):
    __tablename__ = "audit_log"
    __table_args__ = (one_of("action", AuditAction),)

    id: Mapped[uuid_pk]
    action: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    """Who did it."""
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    """The account it was done to (a member added, removed or changed), if any."""
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    """Codes and data only (e.g. `{"role": "admin"}`), never sentences or personal text."""
    created_at: Mapped[created_at]
