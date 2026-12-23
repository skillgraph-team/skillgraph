"""What the fixed rules find in a user's sources, whatever kind each one is. Both profile
builds start here: the rules' (app/services/skill_profile.py) and the agents'
(app/services/build_profile_workflow.py). Nothing is saved.

    sources = sources_of(session, user_id)
    findings = source_findings(session, sources)   # source id -> its findings

Code evidence is limited per skill over all the repos (`limit_code_findings`, M18.3).

A new kind of source is added in one place: `_find` picks the finder for each kind.
"""

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Profile, Skill, Source
from app.db.values import CV_KINDS
from app.services.certificate_evidence import certificate_findings
from app.services.confirmation_evidence import confirmation_findings
from app.services.cv_evidence import cv_findings
from app.services.experience_evidence import experience_findings
from app.services.portfolio_evidence import portfolio_findings
from app.services.project_evidence import project_findings
from app.services.repo_evidence import repo_findings
from app.services.self_test_evidence import self_test_findings
from app.skills.code_finder import limit_code_findings
from app.skills.findings import Finding
from app.skills.index import SkillIndex, load_index


class SkillListNotLoadedError(Exception):
    """The `skills` table is empty: run `uv run python -m app.skills.taxonomy` first."""

    code = "skill_list_not_loaded"


def sources_of(session: Session, user_id: uuid.UUID) -> list[Source]:
    """The user's sources, oldest first."""
    return list(
        session.scalars(
            select(Source).where(Source.user_id == user_id).order_by(Source.created_at, Source.id)
        )
    )


def source_findings(
    session: Session, sources: Sequence[Source], *, today: date | None = None
) -> dict[uuid.UUID, list[Finding]]:
    """`sources` belong to one user. `today` decides how old a repo is (default: today)."""
    if session.scalar(select(Skill.id).limit(1)) is None:
        raise SkillListNotLoadedError
    if not sources:
        return {}
    index = load_index(session)
    username = session.scalar(
        select(Profile.github_username).where(Profile.user_id == sources[0].user_id)
    )
    found = {s.id: _find(session, s, index, username, today) for s in sources}
    return limit_code_findings(found)


def _find(
    session: Session, source: Source, index: SkillIndex, username: str | None, today: date | None
) -> list[Finding]:
    kind = source.kind
    if kind in CV_KINDS:
        return cv_findings(source, index)
    if kind == "github_repo":
        return repo_findings(source, index, github_username=username, today=today)
    if kind == "manual_project":
        return project_findings(session, source, index)
    if kind == "manual_experience":
        return experience_findings(session, source, index)
    if kind == "portfolio":
        return portfolio_findings(source, index)
    if kind == "certificate":
        return certificate_findings(source, index)
    if kind == "self_test":
        return self_test_findings(session, source)
    if kind == "confirmation":
        return confirmation_findings(source)
    raise ValueError(f"no finder for {kind} sources")
