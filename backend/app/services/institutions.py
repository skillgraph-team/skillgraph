"""Institution cohorts and student linking (M15.2, D-026, docs/design/institutions.md).

Institution side (members of a **verified** university or training center; employers
and unverified organizations get `NotAllowedError`, outsiders the organization's 404):
- `create_cohort(user, org_id, name)`: a cohort with a new invite code (8 characters,
  no 0/O/1/I so it can be read aloud and typed); audited `cohort_created`.
- `list_cohorts(user, org_id)`: newest first. `linked` is the number of linked students,
  or None below `MIN_GROUP` (10): the minimum group size applies to every figure (§4).
- `close_cohort(user, org_id, cohort_id)`: no new links; existing links stay. Audited.

Student side:
- `link(user, code, consent)`: needs `consent=True` (`ConsentRequiredError`); the code
  (case ignored) must belong to an open cohort of a verified institution
  (`CodeNotFoundError`); once per cohort (`AlreadyLinkedError`).
- `my_links(user)`, `unlink(user, link_id)`: unlinking deletes the row at once.

**The gate for every figure (M15.3–M15.5):** `linked_students(org_id, cohort_id)` is a
query of the ids of students linked to the institution (or one cohort), read fresh on
every request. Unlinking, deleting the cohort or deleting the account removes them.

Flushes but never commits.
"""

import secrets
import uuid
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.auth.permissions import NotAllowedError, require_member, require_verified
from app.db.models import Cohort, InstitutionLink, Organization, User
from app.services import audit

MIN_GROUP = 10
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
INSTITUTION_KINDS = ("university", "training_center")


class ConsentRequiredError(Exception):
    code = "institution_consent_required"


class CodeNotFoundError(Exception):
    code = "code_not_found"


class AlreadyLinkedError(Exception):
    code = "already_linked"


class LinkNotFoundError(Exception):
    code = "not_found"


class CohortView(BaseModel):
    id: uuid.UUID
    name: str
    code: str
    closed: bool
    created_at: datetime
    linked: int | None
    """Linked students; None when fewer than 10 (minimum group size)."""


class LinkView(BaseModel):
    id: uuid.UUID
    institution: str
    cohort: str
    consented_at: datetime


def create_cohort(session: Session, user: User, org_id: uuid.UUID, name: str) -> CohortView:
    _require_institution(session, user, org_id)
    cohort = Cohort(organization_id=org_id, name=name, code=_new_code(session))
    session.add(cohort)
    session.flush()
    audit.record(session, "cohort_created", actor=user.id, organization=org_id,
                 details={"cohort_id": str(cohort.id)})  # fmt: skip
    return _view(session, cohort)


def list_cohorts(session: Session, user: User, org_id: uuid.UUID) -> list[CohortView]:
    _require_institution(session, user, org_id)
    rows = session.scalars(
        select(Cohort)
        .where(Cohort.organization_id == org_id)
        .order_by(Cohort.created_at.desc(), Cohort.id)
    )
    return [_view(session, c) for c in rows]


def close_cohort(
    session: Session, user: User, org_id: uuid.UUID, cohort_id: uuid.UUID
) -> CohortView:
    _require_institution(session, user, org_id)
    cohort = session.get(Cohort, cohort_id)
    if cohort is None or cohort.organization_id != org_id:
        raise LinkNotFoundError(cohort_id)
    if cohort.closed_at is None:
        cohort.closed_at = datetime.now(UTC)
        session.flush()
        audit.record(session, "cohort_closed", actor=user.id, organization=org_id,
                     details={"cohort_id": str(cohort.id)})  # fmt: skip
    return _view(session, cohort)


def link(session: Session, user: User, code: str, *, consent: bool) -> LinkView:
    if not consent:
        raise ConsentRequiredError
    found = session.execute(
        select(Cohort, Organization)
        .join(Organization, Organization.id == Cohort.organization_id)
        .where(
            Cohort.code == code.strip().upper(),
            Cohort.closed_at.is_(None),
            Organization.verified_at.is_not(None),
            Organization.kind.in_(INSTITUTION_KINDS),
        )
    ).one_or_none()
    if found is None:
        raise CodeNotFoundError
    cohort, org = found
    existing = session.scalar(
        select(InstitutionLink).where(
            InstitutionLink.user_id == user.id, InstitutionLink.cohort_id == cohort.id
        )
    )
    if existing is not None:
        raise AlreadyLinkedError
    row = InstitutionLink(user_id=user.id, cohort_id=cohort.id, consented_at=datetime.now(UTC))
    session.add(row)
    session.flush()
    return LinkView(
        id=row.id, institution=org.name, cohort=cohort.name, consented_at=row.consented_at
    )


def my_links(session: Session, user: User) -> list[LinkView]:
    rows = session.execute(
        select(InstitutionLink, Cohort, Organization)
        .join(Cohort, Cohort.id == InstitutionLink.cohort_id)
        .join(Organization, Organization.id == Cohort.organization_id)
        .where(InstitutionLink.user_id == user.id)
        .order_by(InstitutionLink.created_at)
    ).all()
    return [
        LinkView(id=row.id, institution=org.name, cohort=cohort.name, consented_at=row.consented_at)
        for row, cohort, org in rows
    ]


def unlink(session: Session, user: User, link_id: uuid.UUID) -> None:
    row = session.get(InstitutionLink, link_id)
    if row is None or row.user_id != user.id:
        raise LinkNotFoundError(link_id)
    session.delete(row)
    session.flush()


def linked_students(
    org_id: uuid.UUID | str, cohort_id: uuid.UUID | str | None = None
) -> Select[uuid.UUID]:
    query = (
        select(InstitutionLink.user_id)
        .join(Cohort, Cohort.id == InstitutionLink.cohort_id)
        .where(Cohort.organization_id == org_id)
        .distinct()
    )
    if cohort_id is not None:
        query = query.where(Cohort.id == cohort_id)
    return query


def _require_institution(session: Session, user: User, org_id: uuid.UUID) -> None:
    require_member(session, user, org_id)
    org = session.get_one(Organization, org_id)
    require_verified(org)
    if org.kind not in INSTITUTION_KINDS:
        raise NotAllowedError(org_id)


def _new_code(session: Session) -> str:
    """A code no cohort uses yet. 32^8 codes: a clash is very unlikely, a few retries
    are plenty."""
    for _ in range(10):
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))
        if session.scalar(select(Cohort.id).where(Cohort.code == code)) is None:
            return code
    raise RuntimeError("no free cohort code after 10 tries")


def _view(session: Session, cohort: Cohort) -> CohortView:
    count = (
        session.scalar(
            select(func.count())
            .select_from(InstitutionLink)
            .where(InstitutionLink.cohort_id == cohort.id)
        )
        or 0
    )
    return CohortView(
        id=cohort.id,
        name=cohort.name,
        code=cohort.code,
        closed=cohort.closed_at is not None,
        created_at=cohort.created_at,
        linked=count if count >= MIN_GROUP else None,
    )
