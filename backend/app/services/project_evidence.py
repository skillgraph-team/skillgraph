"""The skills the rules find in a manual project (M4.10): reads the project behind a
`manual_project` source and runs the project finder (app/skills/project_finder.py) on its
title and description. Nothing is saved here.
"""

from sqlalchemy.orm import Session

from app.db.models import ManualProject, Source
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.project_finder import find_in_project


class NotAProjectError(Exception):
    """The source isn't a manual project: a mistake in the calling code, so it has no API
    error code."""


def project_findings(session: Session, source: Source, index: SkillIndex) -> list[Finding]:
    if source.kind != "manual_project" or source.manual_project_id is None:
        raise NotAProjectError
    project = session.get(ManualProject, source.manual_project_id)
    if project is None:
        raise NotAProjectError
    return find_in_project(project.title, project.description, index, project_id=str(project.id))
