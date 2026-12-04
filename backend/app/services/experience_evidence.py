"""Saves the skills found in a typed experience entry as evidence records (M4.11).

`save_experience_evidence(session, source, index)` reads the experience entry behind a
`manual_experience` source, runs the experience finder (app/skills/experience_finder.py)
on its role and description, and replaces that source's evidence records with the
findings (app/services/evidence_records.py), like the CV, repo and project savers.
"""

from sqlalchemy.orm import Session

from app.db.models import Experience, Source
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.skills.experience_finder import find_in_experience
from app.skills.findings import Finding
from app.skills.index import SkillIndex


class NotAnExperienceError(Exception):
    """The source isn't a typed experience entry: a mistake in the calling code, so it has
    no API error code."""


def experience_findings(session: Session, source: Source, index: SkillIndex) -> list[Finding]:
    """What the rules find in the typed entry, without saving anything."""
    if source.kind != "manual_experience" or source.experience_id is None:
        raise NotAnExperienceError
    entry = session.get(Experience, source.experience_id)
    if entry is None:
        raise NotAnExperienceError
    return find_in_experience(
        entry.role or "", entry.description or "", index, experience_id=str(entry.id)
    )


def save_experience_evidence(
    session: Session, source: Source, index: SkillIndex
) -> list[FoundEvidence]:
    return replace_source_evidence(session, source, experience_findings(session, source, index))
