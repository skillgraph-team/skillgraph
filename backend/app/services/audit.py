"""The audit log (M13.2, D-023): one entry per sensitive action, never changed afterwards.

`record(session, action, actor=..., organization=..., target=..., details=...)` adds an
entry; `entries(session, ...)` lists them newest first, for platform admins. `details`
holds codes and data only, never sentences or personal text. Like the other services
this flushes but never commits: the entry is saved with the action it records.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry
from app.db.values import AuditAction


class AuditView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: AuditAction
    actor_id: uuid.UUID | None
    organization_id: uuid.UUID | None
    target_user_id: uuid.UUID | None
    details: dict[str, Any]
    created_at: datetime


def record(
    session: Session,
    action: AuditAction,
    *,
    actor: uuid.UUID | None,
    organization: uuid.UUID | None = None,
    target: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditEntry(
            action=action,
            actor_id=actor,
            organization_id=organization,
            target_user_id=target,
            details=details or {},
            # The real clock: the database's now() is the transaction's start, which would
            # give several actions of one request the same time and no order.
            created_at=datetime.now(UTC),
        )
    )
    session.flush()


def entries(
    session: Session, *, organization: uuid.UUID | None = None, limit: int = 100
) -> list[AuditView]:
    query = select(AuditEntry).order_by(AuditEntry.created_at.desc(), AuditEntry.id).limit(limit)
    if organization is not None:
        query = query.where(AuditEntry.organization_id == organization)
    return [AuditView.model_validate(row) for row in session.scalars(query)]
