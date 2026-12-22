"""Typed experience entries as evidence (M4.11, D-033): the experience endpoints use these
instead of the generic entry functions in app/services/profiles.py, so that an entry is
always also an evidence source, exactly like a CV's experience section.

- `add_experience` / `replace_experience` save the entry (via profiles.py), then create or
  update its `sources` row (kind `manual_experience`, title = role at organization, text =
  role and description), then rebuild the user's skills (app/services/skill_profile.py).
- `delete_experience` deletes the entry; its source and evidence go with it (ON DELETE
  CASCADE). Then skills left without evidence are removed and the rest recomputed.

The same shape as typed projects (app/services/manual_projects.py, M4.10). If the skill
list isn't loaded yet, an entry still saves: its old evidence is removed, and skills
appear at the next build. Like the other services this flushes but never commits.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Experience, Source, User
from app.ingestion.language import detect_language
from app.services import profiles
from app.services.evidence_records import replace_source_evidence
from app.services.skill_profile import build_profile, recompute_skills
from app.services.source_findings import SkillListNotLoadedError


def add_experience(session: Session, user: User, fields: dict[str, Any]) -> Experience:
    entry = profiles.add_entry(session, user, Experience, fields)
    _sync(session, user, entry)
    return entry


def replace_experience(
    session: Session, user: User, entry_id: uuid.UUID, fields: dict[str, Any]
) -> Experience:
    entry = profiles.replace_entry(session, user, Experience, entry_id, fields)
    _sync(session, user, entry)
    return entry


def delete_experience(session: Session, user: User, entry_id: uuid.UUID) -> None:
    profiles.delete_entry(session, user, Experience, entry_id)
    recompute_skills(session, user)


def _sync(session: Session, user: User, entry: Experience) -> None:
    source = session.scalar(select(Source).where(Source.experience_id == entry.id))
    if source is None:
        source = Source(user_id=user.id, kind="manual_experience", experience_id=entry.id)
        session.add(source)
    source.title = " · ".join(part for part in (entry.role, entry.organization) if part)
    source.text = "\n".join(part for part in (entry.role, entry.description) if part)
    source.language = detect_language(source.text) if source.text else None
    session.flush()
    try:
        build_profile(session, user, cause="new_source")
    except SkillListNotLoadedError:
        replace_source_evidence(session, source, [])
        recompute_skills(session, user, cause="new_source")
