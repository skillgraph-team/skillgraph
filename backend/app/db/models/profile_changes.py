"""Profile history (M12.7, D-046): one row per skill that changed in one rebuild.

- `build_id`: groups the rows of one rebuild (a run id for the agents, a new id for the rules).
- `change`: `added`, `removed`, or `changed` (status or confidence moved).
- `status_before` / `confidence_before` are empty for `added`; the `after` ones for `removed`.
- `cause`: why the profile was rebuilt (`ProfileChangeCause`).
- `evidence`: codes plus data behind the new state, `[{"type", "source_id", "judgement",
  "reason_code"}]` (empty for `removed`). Not foreign keys: evidence rows are replaced on
  every rebuild, so the history keeps a copy.
Deleting the user deletes their history (`user_ref`, ON DELETE CASCADE).
"""

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, user_ref, uuid_pk
from app.db.values import Confidence, ProfileChangeCause, ProfileChangeKind, Status


class ProfileChange(Base):
    __tablename__ = "profile_changes"
    __table_args__ = (
        one_of("change", ProfileChangeKind),
        one_of("cause", ProfileChangeCause),
        one_of("status_before", Status, nullable=True),
        one_of("status_after", Status, nullable=True),
        one_of("confidence_before", Confidence, nullable=True),
        one_of("confidence_after", Confidence, nullable=True),
        Index("ix_profile_changes_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref]
    build_id: Mapped[uuid.UUID]
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    change: Mapped[str] = mapped_column(String(10))
    cause: Mapped[str] = mapped_column(String(20))
    status_before: Mapped[str | None] = mapped_column(String(20))
    confidence_before: Mapped[str | None] = mapped_column(String(10))
    status_after: Mapped[str | None] = mapped_column(String(20))
    confidence_after: Mapped[str | None] = mapped_column(String(10))
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    created_at: Mapped[created_at]
