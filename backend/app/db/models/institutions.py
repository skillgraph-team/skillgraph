"""Institution cohorts and the students linked to them (M15.2, D-026,
docs/design/institutions.md).

- `cohorts`: one invite code of a university or training center, per programme and
  year ("M2 Informatique 2026"). `code` is unique; `closed_at` set means no new links.
  Deleting the organization deletes its cohorts and their links.
- `institution_links`: one student in one cohort, with the time they consented.
  Deleting the account or the cohort deletes the link, so the student leaves every
  figure at once (figures are always computed from these rows, never stored).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, user_ref, uuid_pk


class Cohort(Base):
    __tablename__ = "cohorts"

    id: Mapped[uuid_pk]
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(8), unique=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[created_at]


class InstitutionLink(Base):
    __tablename__ = "institution_links"
    __table_args__ = (UniqueConstraint("user_id", "cohort_id"),)

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    cohort_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorts.id", ondelete="CASCADE"), index=True
    )
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[created_at]
