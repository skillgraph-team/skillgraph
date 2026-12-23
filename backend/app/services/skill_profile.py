"""Builds a user's skills from their sources with System A, the fixed rules (M4.5), and
reads them back with their evidence.

`build_profile(session, user)` does, in order:
1. Run the finder for each of the user's sources (app/services/source_findings.py).
2. Judge every link (evidence × skill) with `judge` (app/skills/judge.py).
3. Save the evidence, the links, and each skill's status and confidence
   (`save_profile`, app/services/profile_save.py), as an agent build does.

Running it again gives the same result. Skill rows are updated in place, so their ids
and the user's corrections (hidden, disputed, note) stay. A skill none of the evidence
names any more is deleted ("no skill without a source"). User-added skills aren't read
yet (a later slice).

`recompute_skills(session, user)` is the light version for after a source is deleted
(M4.10): it runs no finder, only removes skills left without any link and recomputes
the status and confidence of the others from the links that remain.

`list_skills` returns each skill with its names, status, confidence, the reason (a code
and the evidence id, computed from the links, so it can't go stale), the corrections, and
its evidence. `update_skill` changes only the corrections; status and confidence never.

Like the other services this flushes but never commits.
"""

import uuid
from collections import defaultdict
from datetime import date
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AgentRun,
    Evidence,
    Skill,
    Source,
    User,
    UserSkill,
    UserSkillEvidence,
)
from app.db.values import (
    Confidence,
    EvidenceType,
    Judgement,
    Language,
    ProfileChangeCause,
    SourceLanguage,
    Status,
)
from app.services import profile_history
from app.services.evidence_records import replace_source_evidence
from app.services.profile_save import (
    drafts_of,
    evidence_by_skill,
    rules_judgements,
    save_profile,
)
from app.services.repo_reading import ReposState, repos_state
from app.services.source_findings import source_findings, sources_of
from app.services.source_fingerprint import RULES_ONLY_SOURCES
from app.services.user_lock import lock_user
from app.skills.code_check import CodeCheck, code_check, self_described
from app.skills.judge import judge
from app.skills.status_rules import CONFIDENCE_ORDER, STATUS_ORDER, Link, compute

CORRECTIONS = frozenset({"hidden", "disputed", "note"})


class UserSkillNotFoundError(Exception):
    """No skill with this id on this user's profile."""


class EvidenceView(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID | None
    type: EvidenceType
    quote: str
    location: dict[str, Any]
    language: SourceLanguage
    judgement: Judgement
    reason_code: str
    explanation: str | None = None
    """The Evidence Agent's sentence for this link (System C, M6.4); None for the rules."""


class ReasonView(BaseModel):
    code: str
    evidence_id: uuid.UUID | None


class SkillView(BaseModel):
    id: uuid.UUID
    skill_id: str
    names: dict[str, str]
    """{"en": ..., "fr": ..., "ar": ...}; the screen shows the one for its language."""
    category: str | None
    status: Status
    confidence: Confidence
    reason: ReasonView
    hidden: bool
    disputed: bool
    note: str | None
    produced_by: str
    """Which system built it: `rules` or `multi_agent`."""
    agent_run_id: uuid.UUID | None
    """The agent run that built it (the AI agents), for the link to its timeline."""
    agent_language: Language | None
    """The language that run wrote in: the evidence `explanation`s are in it (#142)."""
    code_check: CodeCheck | None
    """How the CV and the code compare for it (evidence model §11, D-048), worked out when
    read; None unless `repos` is `read`. For the user only: employers never see it."""
    self_described: bool
    """Only the student's own words support it: the CV, their website, what they typed
    (evidence model §11, D-050, D-051), worked out when read. The student's screens then say
    "Described by you" for `demonstrated`; the status itself doesn't change. Employers get it
    only through `shown_skills` (app/services/candidates.py), which checks the consent."""
    repos: ReposState
    """The same for every skill: `none` imported, `not_read` by a build since they were
    imported, or `read`. For the user only."""
    evidence: list[EvidenceView]


# --- building ------------------------------------------------------------------------------


def build_profile(
    session: Session,
    user: User,
    *,
    today: date | None = None,
    cause: ProfileChangeCause = "rebuild",
) -> list[SkillView]:
    lock_user(session, user)  # no source may go between reading it and saving its evidence
    sources = sources_of(session, user.id)
    drafts = drafts_of(source_findings(session, sources, today=today))
    judged = {skill: rules_judgements(items) for skill, items in evidence_by_skill(drafts).items()}
    save_profile(
        session,
        user,
        source_ids=[s.id for s in sources],
        drafts=drafts,
        judged=judged,
        cause=cause,
    )
    return list_skills(session, user)


def add_rules_only_source(
    session: Session,
    user: User,
    source: Source,
    *,
    today: date | None = None,
    cause: ProfileChangeCause = "assessment",
) -> None:
    """A self-test finished or a person confirmed a skill: bring `source` into the profile.

    A profile built by the rules is rebuilt by the rules, as before. A profile the AI
    agents built (some skill says `multi_agent`) is **not** rebuilt: the source's evidence
    is saved and judged by the rules (agents never judge these, D-040), linked to its
    skill, and only that skill's status and confidence are worked out again from its links.
    Every other skill keeps the agents' judgements, explanations and run (D-044's rule
    that an agent profile is never downgraded to the rules)."""
    if source.kind not in RULES_ONLY_SOURCES:
        raise ValueError(f"{source.kind} sources are judged by the agents: rebuild instead")
    agents_built = session.scalar(
        select(UserSkill.id)
        .where(UserSkill.user_id == user.id, UserSkill.produced_by == "multi_agent")
        .limit(1)
    )
    if agents_built is None:
        build_profile(session, user, today=today, cause=cause)
        return

    before = profile_history.snapshot(session, user)
    # Replaces the source's old evidence; its old links go with it (ON DELETE CASCADE).
    findings = source_findings(session, [source], today=today)[source.id]
    found = replace_source_evidence(session, source, findings)
    rows = {
        row.skill_id: row
        for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id))
    }
    affected: set[str] = {str(source.details.get("skill_id", ""))} - {""}
    for item in found:
        evidence = item.evidence
        judged = judge(evidence.type, evidence.quote, evidence.location)  # type: ignore[arg-type]
        for skill_id in item.skill_ids:
            affected.add(skill_id)
            row = rows.get(skill_id)
            if row is None:  # a skill the profile didn't have: the rules add it
                row = UserSkill(user_id=user.id, skill_id=skill_id, produced_by="rules",
                                status="claimed", confidence="low")  # fmt: skip
                session.add(row)
                session.flush()
                rows[skill_id] = row
            session.add(
                UserSkillEvidence(
                    user_skill_id=row.id,
                    evidence_id=evidence.id,
                    user_id=user.id,
                    judgement=judged.judgement,
                    reason_code=judged.reason_code,
                )  # fmt: skip
            )
    session.flush()
    evidence_by_row = _evidence_by_skill(session, user)
    for skill_id in affected:
        row = rows.get(skill_id)
        if row is None:
            continue
        links = evidence_by_row.get(row.id)
        if not links:
            session.delete(row)  # no skill without a source
            continue
        result = compute([_link(e) for e in links])
        row.status, row.confidence = result.status, result.confidence
    session.flush()
    profile_history.record_changes(session, user, before, cause=cause)


def recompute_skills(
    session: Session, user: User, *, cause: ProfileChangeCause = "correction"
) -> None:
    """After evidence was deleted: drop skills with no link left, recompute the rest."""
    before = profile_history.snapshot(session, user)
    evidence_by_row = _evidence_by_skill(session, user)
    for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id)):
        evidence = evidence_by_row.get(row.id)
        if not evidence:
            session.delete(row)
            continue
        result = compute([_link(e) for e in evidence])
        row.status, row.confidence = result.status, result.confidence
    session.flush()
    profile_history.record_changes(session, user, before, cause=cause)


# --- reading and correcting -------------------------------------------------------------------


def list_skills(session: Session, user: User) -> list[SkillView]:
    rows = session.execute(
        select(UserSkill, Skill, AgentRun.language)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .outerjoin(AgentRun, AgentRun.id == UserSkill.agent_run_id)
        .where(UserSkill.user_id == user.id)
    ).all()
    evidence_by_row = _evidence_by_skill(session, user)
    repos = repos_state(session, user.id)
    views = [
        _view(row, skill, evidence_by_row[row.id], language, repos=repos)
        for row, skill, language in rows
    ]
    return sorted(
        views,
        key=lambda v: (
            -STATUS_ORDER[v.status],
            -CONFIDENCE_ORDER[v.confidence],
            v.names["en"].lower(),
        ),
    )


def update_skill(
    session: Session, user: User, user_skill_id: uuid.UUID, **changes: Any
) -> SkillView:
    unknown = set(changes) - CORRECTIONS
    if unknown:
        raise ValueError(f"only corrections can change, not {sorted(unknown)}")
    row = session.get(UserSkill, user_skill_id)
    if row is None or row.user_id != user.id:
        raise UserSkillNotFoundError
    for field, value in changes.items():
        setattr(row, field, value)
    session.flush()
    skill = session.get(Skill, row.skill_id)
    assert skill is not None  # the foreign key guarantees it
    run = session.get(AgentRun, row.agent_run_id) if row.agent_run_id else None
    language = run.language if run else None
    evidence = _evidence_by_skill(session, user)[row.id]
    return _view(row, skill, evidence, language, repos=repos_state(session, user.id))


def _evidence_by_skill(session: Session, user: User) -> dict[uuid.UUID, list[EvidenceView]]:
    out: dict[uuid.UUID, list[EvidenceView]] = defaultdict(list)
    rows = session.execute(
        select(UserSkillEvidence, Evidence)
        .join(Evidence, Evidence.id == UserSkillEvidence.evidence_id)
        .where(UserSkillEvidence.user_id == user.id)
    ).all()
    for link, evidence in rows:
        out[link.user_skill_id].append(
            EvidenceView(
                id=evidence.id,
                source_id=evidence.source_id,
                type=evidence.type,
                quote=evidence.quote,
                location=evidence.location,
                language=evidence.language,
                judgement=link.judgement,
                reason_code=link.reason_code,
                explanation=link.explanation,
            )
        )
    for items in out.values():  # supporting evidence first, then a fixed order
        items.sort(key=lambda e: (e.judgement != "supports", e.type, e.quote, str(e.id)))
    return out


def _view(
    row: UserSkill,
    skill: Skill,
    evidence: list[EvidenceView],
    language: str | None,
    *,
    repos: ReposState,
) -> SkillView:
    links = [_link(e) for e in evidence]
    result = compute(links)
    reason_id = uuid.UUID(result.reason.evidence_id) if result.reason.evidence_id else None
    return SkillView(
        id=row.id,
        skill_id=row.skill_id,
        names={
            "en": skill.name_en,
            "fr": skill.name_fr or skill.name_en,
            "ar": skill.name_ar or skill.name_en,
        },
        category=skill.category,
        status=row.status,
        confidence=row.confidence,
        reason=ReasonView(code=result.reason.code, evidence_id=reason_id),
        hidden=row.hidden,
        disputed=row.disputed,
        note=row.note,
        produced_by=row.produced_by,
        agent_run_id=row.agent_run_id,
        agent_language=_language(language),
        code_check=code_check(links, skill.category, repos_read=repos == "read"),
        self_described=self_described(links),
        repos=repos,
        evidence=evidence,
    )


def _language(value: str | None) -> Language | None:
    for language in ("en", "fr", "ar"):
        if value == language:
            return language
    return None


def _link(evidence: EvidenceView) -> Link:
    return Link(
        evidence_id=str(evidence.id),
        source_id=str(evidence.source_id) if evidence.source_id else None,
        type=evidence.type,
        judgement=evidence.judgement,
        reason_code=evidence.reason_code,
        location=evidence.location,
    )
