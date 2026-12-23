"""Candidate search for employers (M14.3, D-025, docs/design/sharing.md §2–§4).

Who: members of a **verified employer** (`NotAllowedError` otherwise; outsiders get the
organization's 404). Whom: only students the sharing gate lets through
(`shared_students`, app/services/sharing.py), read fresh on every request.

`search(user, org_id, query, secret)`, step by step:
1. Check the caller and the organization's search limit (`SEARCHES_PER_HOUR`).
2. For every shared student, read their skills as on their own skills screen
   (`list_skills`), leaving out hidden and disputed ones.
3. A requested skill is met by that skill or any skill below it in the skill list
   (a PostgreSQL skill meets "sql"), at `min_status` and `min_confidence` or above. The
   best such skill counts. A student must meet **every** requested skill.
4. Rank by the met skills' status, then confidence, then supporting evidence (sums over
   the requested skills), then candidate code, so the order is stable. At most
   `MAX_RESULTS`.
5. Audit: one `candidates_searched` (skills, result count) and one `profile_listed` per
   candidate returned.

`card(user, org_id, code, secret)`: one candidate's card, if the code still resolves to
a shared student (`CandidateNotFoundError` once they turn sharing off); audited as
`profile_viewed`, within `VIEWS_PER_DAY` per organization.

**Cards are pseudonymous:** a candidate code per organization (`C-` + an HMAC of the
organization and student ids with the server secret: stable for one organization,
different for every other, not reversible), the sharing level, studies (degree and field,
no institution or dates), and the shown skills with status and confidence. At
`skills_with_evidence` each skill adds evidence summaries: kind, month and reason code;
never a quote, title or link.

**`shown_skills` is the one place where a student's skills leave for a recruiter feature**
(search, card, comparison). It gives a `ShownSkill`, never the student's own `SkillView`, and
sets `self_described` (D-051: only the candidate's own words support the skill) only if the
student agreed to the sharing text that names it; otherwise it is None. The status, the
filters and the ranking are the same either way. Flushes but never commits.
"""

import hashlib
import hmac
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import NotAllowedError, require_member, require_verified
from app.db.models import (
    AuditEntry,
    Education,
    Evidence,
    Organization,
    Profile,
    SkillRelation,
    User,
)
from app.db.values import AuditAction, Confidence, SharingLevel, Status
from app.services import audit
from app.services.sharing import agreed_to_present_text, shared_students, sharing_level_of
from app.services.skill_profile import EvidenceView, list_skills
from app.skills.status_rules import CONFIDENCE_ORDER, STATUS_ORDER

SEARCHES_PER_HOUR = 30
VIEWS_PER_DAY = 300
MAX_RESULTS = 50


class CandidateNotFoundError(Exception):
    code = "candidate_not_found"


class RateLimitedError(Exception):
    code = "rate_limited"


class CandidateQuery(BaseModel):
    skills: list[str]
    min_status: Status = "claimed"
    min_confidence: Confidence = "low"


class ShownSkill(BaseModel):
    """A skill as recruiter features may use it; see `shown_skills`."""

    skill_id: str
    names: dict[str, str]
    status: Status
    confidence: Confidence
    self_described: bool | None
    evidence: list[EvidenceView]
    """For the summaries: its quotes never leave the services."""


class EvidenceSummary(BaseModel):
    kind: str
    """cv, github_repo, project, certificate, self_test, assessment or user_added."""
    month: str
    """When the evidence was found, `YYYY-MM`."""
    reason_code: str


class CandidateSkill(BaseModel):
    skill_id: str
    names: dict[str, str]
    status: Status
    confidence: Confidence
    self_described: bool | None
    """Only the candidate's own words support it (D-051). None: the candidate hasn't agreed
    to the sharing text that says so."""
    evidence: list[EvidenceSummary]
    """Empty unless the student shares `skills_with_evidence`."""


class Studies(BaseModel):
    degree: str | None
    field_of_study: str | None


class CandidateCard(BaseModel):
    code: str
    level: SharingLevel
    studies: list[Studies]
    skills: list[CandidateSkill]


def candidate_code(secret: str, org_id: uuid.UUID, student_id: uuid.UUID) -> str:
    digest = hmac.new(secret.encode(), f"{org_id}:{student_id}".encode(), hashlib.sha256)
    return f"C-{digest.hexdigest()[:10].upper()}"


def search(
    session: Session, user: User, org_id: uuid.UUID, query: CandidateQuery, *, secret: str
) -> list[CandidateCard]:
    require_employer(session, user, org_id)
    check_limit(session, org_id, "candidates_searched", timedelta(hours=1), SEARCHES_PER_HOUR)
    below = skills_below(session)
    found: list[tuple[tuple[int, int, int], str, uuid.UUID]] = []
    for student_id in session.scalars(shared_students()):
        shown = shown_skills(session, student_id)
        score = _score(shown, query, below)
        if score is not None:
            found.append((score, candidate_code(secret, org_id, student_id), student_id))
    found.sort(key=lambda f: (-f[0][0], -f[0][1], -f[0][2], f[1]))
    found = found[:MAX_RESULTS]

    audit.record(session, "candidates_searched", actor=user.id, organization=org_id,
                 details={"skills": query.skills, "results": len(found)})  # fmt: skip
    cards = []
    for _, code, student_id in found:
        audit.record(session, "profile_listed", actor=user.id, organization=org_id,
                     target=student_id, details={"code": code})  # fmt: skip
        cards.append(_card(session, student_id, code))
    return cards


def card(
    session: Session, user: User, org_id: uuid.UUID, code: str, *, secret: str
) -> CandidateCard:
    require_employer(session, user, org_id)
    check_limit(session, org_id, "profile_viewed", timedelta(days=1), VIEWS_PER_DAY)
    student_id = resolve(session, org_id, code, secret=secret)
    audit.record(session, "profile_viewed", actor=user.id, organization=org_id,
                 target=student_id, details={"code": code})  # fmt: skip
    return _card(session, student_id, code)


def resolve(session: Session, org_id: uuid.UUID, code: str, *, secret: str) -> uuid.UUID:
    """The shared student behind an organization's candidate code, or
    `CandidateNotFoundError` (unknown, or no longer sharing)."""
    for student_id in session.scalars(shared_students()):
        if hmac.compare_digest(candidate_code(secret, org_id, student_id), code):
            return student_id
    raise CandidateNotFoundError(code)


def require_employer(session: Session, user: User, org_id: uuid.UUID) -> None:
    require_member(session, user, org_id)
    org = session.get_one(Organization, org_id)
    require_verified(org)
    if org.kind != "employer":
        raise NotAllowedError(org_id)


def check_limit(
    session: Session,
    org_id: uuid.UUID,
    action: AuditAction,
    window: timedelta,
    limit: int,
    *,
    adding: int = 1,
) -> None:
    """`adding`: how many entries the action is about to write (a comparison writes one
    view per candidate)."""
    since = datetime.now(UTC) - window
    count = session.scalar(
        select(func.count())
        .select_from(AuditEntry)
        .where(
            AuditEntry.organization_id == org_id,
            AuditEntry.action == action,
            AuditEntry.created_at >= since,
        )
    )
    if (count or 0) + adding > limit:
        raise RateLimitedError(org_id)


def skills_below(session: Session) -> dict[str, set[str]]:
    """Each skill that has skills below it in the skill list, with all of them and itself.
    A skill with nothing below it isn't listed: it is met only by itself."""
    children: dict[str, set[str]] = defaultdict(set)
    for child, parent in session.execute(select(SkillRelation.child_id, SkillRelation.parent_id)):
        children[parent].add(child)

    def below(skill_id: str) -> set[str]:
        out, todo = {skill_id}, [skill_id]
        while todo:  # bounded: each skill is added once
            for child in children[todo.pop()]:
                if child not in out:
                    out.add(child)
                    todo.append(child)
        return out

    return {parent: below(parent) for parent in list(children)}


def shown_skills(session: Session, student_id: uuid.UUID) -> list[ShownSkill]:
    """The student's skills for a recruiter: no hidden or disputed one, and
    `self_described` only with a consent that covers it."""
    student = session.get_one(User, student_id)
    agreed = agreed_to_present_text(session, student_id)
    return [
        ShownSkill(
            skill_id=s.skill_id,
            names=s.names,
            status=s.status,
            confidence=s.confidence,
            self_described=s.self_described if agreed else None,
            evidence=s.evidence,
        )
        for s in list_skills(session, student)
        if not s.hidden and not s.disputed
    ]


def _supporting(skill: ShownSkill) -> int:
    return sum(1 for e in skill.evidence if e.judgement == "supports")


def _score(
    shown: list[ShownSkill], query: CandidateQuery, below: dict[str, set[str]]
) -> tuple[int, int, int] | None:
    status_min = STATUS_ORDER[query.min_status]
    confidence_min = CONFIDENCE_ORDER[query.min_confidence]
    total = (0, 0, 0)
    for wanted in query.skills:
        accepted = below.get(wanted) or {wanted}
        options = [
            (STATUS_ORDER[s.status], CONFIDENCE_ORDER[s.confidence], _supporting(s))
            for s in shown
            if s.skill_id in accepted
            and STATUS_ORDER[s.status] >= status_min
            and CONFIDENCE_ORDER[s.confidence] >= confidence_min
        ]
        if not options:
            return None
        best = max(options)
        total = (total[0] + best[0], total[1] + best[1], total[2] + best[2])
    return total


def _card(session: Session, student_id: uuid.UUID, code: str) -> CandidateCard:
    level = sharing_level_of(session, student_id)
    shown = shown_skills(session, student_id)
    months: dict[uuid.UUID, str] = {}
    if level == "skills_with_evidence":
        ids = [e.id for s in shown for e in s.evidence]
        months = {
            evidence_id: created.strftime("%Y-%m")
            for evidence_id, created in session.execute(
                select(Evidence.id, Evidence.created_at).where(Evidence.id.in_(ids))
            )
        }
    studies = session.execute(
        select(Education.degree, Education.field_of_study)
        .join(Profile, Profile.id == Education.profile_id)
        .where(Profile.user_id == student_id)
        .order_by(Education.position)
    ).all()
    return CandidateCard(
        code=code,
        level=level,
        studies=[Studies(degree=d, field_of_study=f) for d, f in studies],
        skills=[
            CandidateSkill(
                skill_id=s.skill_id,
                names=s.names,
                status=s.status,
                confidence=s.confidence,
                self_described=s.self_described,
                evidence=[
                    EvidenceSummary(
                        kind=evidence_kind(e.type), month=months[e.id], reason_code=e.reason_code
                    )
                    for e in s.evidence
                    if e.judgement == "supports" and e.id in months
                ],
            )
            for s in shown
        ],
    )


def evidence_kind(evidence_type: str) -> str:
    if evidence_type.startswith("cv_"):
        return "cv"
    if evidence_type.startswith("repo_"):
        return "github_repo"
    return "project" if evidence_type == "manual_project" else evidence_type
