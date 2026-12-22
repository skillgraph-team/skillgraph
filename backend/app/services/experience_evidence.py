"""The skills the rules find in a typed experience entry (M4.11): reads the entry behind a
`manual_experience` source and runs the experience finder (app/skills/experience_finder.py)
on its role and description. Nothing is saved here.
"""

from sqlalchemy.orm import Session

from app.db.models import Experience, Source
from app.skills.experience_finder import find_in_experience
from app.skills.findings import Finding
from app.skills.index import SkillIndex


class NotAnExperienceError(Exception):
    """The source isn't a typed experience entry: a mistake in the calling code, so it has
    no API error code."""


def experience_findings(session: Session, source: Source, index: SkillIndex) -> list[Finding]:
    if source.kind != "manual_experience" or source.experience_id is None:
        raise NotAnExperienceError
    entry = session.get(Experience, source.experience_id)
    if entry is None:
        raise NotAnExperienceError
    return find_in_experience(
        entry.role or "", entry.description or "", index, experience_id=str(entry.id)
    )
