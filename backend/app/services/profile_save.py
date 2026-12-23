"""Saves a built profile, whoever judged it: the rules (app/services/skill_profile.py) or
the agents (System C, M6.4, app/services/build_profile_workflow.py), and says what changed
since the last build.

A build has two parts, both plain values, so nothing is written until it's complete:
- `drafts`: every piece of evidence found, numbered "e1", "e2", ... (`drafts_of`).
- `judged`: for each skill, its judged pieces. `rules_judgements` gives the rules' (all of
  a rules build, and what the agents left out of theirs).

`save_profile(session, user, drafts, judged, run_id=...)`, in order:
1. Note each skill's status and confidence before (for the changes).
2. For each source the build read, replace its evidence records with the drafts found in
   it (app/services/evidence_records.py). The old links go with the old records. A repo is
   marked as read (app/services/repo_reading.py), unless it changed during an agents' run.
3. Delete the skills no evidence names any more ("no skill without a source").
4. For each judged skill: save the links with their judgement, reason code and the agents'
   explanation, and the status and confidence the rules compute from them
   (app/skills/status_rules.py). `produced_by` is "multi_agent" for a run in which an agent
   answered, else "rules" (a rules build, or a run that needed no agent, M18.8).
   Skill rows are updated in place, so their ids and the user's corrections (hidden,
   disputed, note) stay.
5. Return the changes: skills added, removed, and those whose status or confidence moved,
   plus `judged_by_rules`: the saved skills whose links the rules judged because the
   Evidence Agent failed (the workflow passes them; their links have no explanation).
   The same changes go into the profile history with `cause` (M12.7,
   app/services/profile_history.py), grouped under the run's id.

Like the other services this flushes but never commits.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.evidence import EvidenceItem
from app.db.models import Evidence, Source, User, UserSkill, UserSkillEvidence
from app.db.values import ProfileChangeCause
from app.services import profile_history
from app.services.evidence_records import replace_source_evidence
from app.services.repo_reading import mark_read
from app.services.source_fingerprint import sources_fingerprint
from app.services.user_lock import lock_user
from app.skills.findings import Finding
from app.skills.judge import judge
from app.skills.status_rules import Link, compute


@dataclass(frozen=True)
class EvidenceDraft:
    """A piece of evidence found by a build, not saved yet. `draft_id` (e.g. "e7") is the
    id the agents cite; it becomes a real evidence id when saved."""

    draft_id: str
    source_id: uuid.UUID
    finding: Finding


class JudgedLink(BaseModel):
    evidence_id: str
    """The draft id."""
    judgement: str
    reason_code: str
    explanation: str | None = None


class SkillState(BaseModel):
    status: str
    confidence: str


class SkillChange(BaseModel):
    skill_id: str
    before: SkillState
    after: SkillState


class ProfileChanges(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[SkillChange]
    unchanged: int
    judged_by_rules: list[str] = []
    """Saved skills the rules judged because the Evidence Agent failed (issue #138)."""


# --- before saving ---------------------------------------------------------------------------


def drafts_of(findings: Mapping[uuid.UUID, list[Finding]]) -> list[EvidenceDraft]:
    """Every finding, numbered. `findings`: source id -> what was found in it."""
    found = [(source_id, f) for source_id, in_source in findings.items() for f in in_source]
    return [
        EvidenceDraft(draft_id=f"e{n}", source_id=source_id, finding=finding)
        for n, (source_id, finding) in enumerate(found, start=1)
    ]


def evidence_by_skill(drafts: Iterable[EvidenceDraft]) -> dict[str, list[EvidenceItem]]:
    by_skill: dict[str, list[EvidenceItem]] = defaultdict(list)
    for d in drafts:
        item = EvidenceItem(
            evidence_id=d.draft_id,
            source_id=str(d.source_id),
            type=d.finding.type,
            quote=d.finding.quote,
            language=d.finding.language,
            location=d.finding.location,
        )
        for skill_id in d.finding.skill_ids:
            by_skill[skill_id].append(item)
    return by_skill


def rules_judgements(items: Iterable[EvidenceItem]) -> list[JudgedLink]:
    """The rules' judgement of each piece (app/skills/judge.py), with no explanation."""
    out = []
    for item in items:
        judged = judge(item.type, item.quote, item.location)
        out.append(
            JudgedLink(
                evidence_id=item.evidence_id,
                judgement=judged.judgement,
                reason_code=judged.reason_code,
            )
        )
    return out


# --- saving ----------------------------------------------------------------------------------


def save_profile(
    session: Session,
    user: User,
    *,
    source_ids: Iterable[uuid.UUID],
    drafts: list[EvidenceDraft],
    judged: Mapping[str, list[JudgedLink]],
    run_id: uuid.UUID | None = None,
    agents_answered: bool = True,
    judged_by_rules: Iterable[str] = (),
    cause: ProfileChangeCause = "rebuild",
    read_as: Mapping[uuid.UUID, str] | None = None,
) -> ProfileChanges:
    """`run_id`: the agents' run that built it; None for a build by the rules.
    `agents_answered`: False for a run whose evidence the rules decided alone. `read_as`:
    each source's fingerprint when a background run read it, to notice a repo imported
    again meanwhile; None when the sources were read just now."""
    lock_user(session, user)  # a source being deleted is gone when we look for it below
    history_before = profile_history.snapshot(session, user)
    before = {
        row.skill_id: SkillState(status=row.status, confidence=row.confidence)
        for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id))
    }

    saved: dict[str, Evidence] = {}
    by_source: dict[uuid.UUID, list[EvidenceDraft]] = defaultdict(list)
    for draft in drafts:
        by_source[draft.source_id].append(draft)
    for source_id in source_ids:
        source = session.get(Source, source_id)
        if source is None or source.user_id != user.id:
            continue  # deleted during the run, or not theirs: nothing to save for it
        if source.kind == "github_repo" and (
            read_as is None or read_as.get(source_id) == sources_fingerprint([source])
        ):
            mark_read(source)
        in_source = by_source.get(source_id, [])
        rows = replace_source_evidence(session, source, [d.finding for d in in_source])
        saved.update((d.draft_id, row.evidence) for d, row in zip(in_source, rows, strict=True))

    existing = {
        row.skill_id: row
        for row in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id))
    }
    keep = {
        skill_id for skill_id, links in judged.items() if any(j.evidence_id in saved for j in links)
    }
    for skill_id, row in existing.items():
        if skill_id not in keep:
            session.delete(row)
    session.flush()

    by_run = run_id if agents_answered else None
    after: dict[str, SkillState] = {}
    for skill_id in sorted(keep):
        pairs = [(saved[j.evidence_id], j) for j in judged[skill_id] if j.evidence_id in saved]
        result = compute([_link(evidence, link) for evidence, link in pairs])
        row = existing.get(skill_id) or UserSkill(user_id=user.id, skill_id=skill_id)
        row.status, row.confidence = result.status, result.confidence
        row.produced_by, row.agent_run_id = "multi_agent" if by_run else "rules", by_run
        session.add(row)
        session.flush()
        session.add_all(
            UserSkillEvidence(
                user_skill_id=row.id,
                evidence_id=evidence.id,
                user_id=user.id,
                judgement=link.judgement,
                reason_code=link.reason_code,
                explanation=link.explanation,
            )
            for evidence, link in pairs
        )
        after[skill_id] = SkillState(status=result.status, confidence=result.confidence)
    session.flush()
    profile_history.record_changes(session, user, history_before, cause=cause, build_id=run_id)
    changes = _changes(before, after)
    changes.judged_by_rules = sorted(set(judged_by_rules) & after.keys())
    return changes


def _link(evidence: Evidence, link: JudgedLink) -> Link:
    return Link(
        evidence_id=str(evidence.id),
        source_id=str(evidence.source_id) if evidence.source_id else None,
        type=evidence.type,
        judgement=link.judgement,
        reason_code=link.reason_code,
        location=evidence.location,
    )


def _changes(before: Mapping[str, SkillState], after: Mapping[str, SkillState]) -> ProfileChanges:
    both = sorted(before.keys() & after.keys())
    changed = [
        SkillChange(skill_id=s, before=before[s], after=after[s])
        for s in both
        if before[s] != after[s]
    ]
    return ProfileChanges(
        added=sorted(after.keys() - before.keys()),
        removed=sorted(before.keys() - after.keys()),
        changed=changed,
        unchanged=len(both) - len(changed),
    )
