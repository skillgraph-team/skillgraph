"""Searching the postings (M13.6): text, filters and pagination, for `GET
/opportunities/search`.

How it works:
1. Every visible posting (approved and open, app/opportunities/visibility.py) is read
   with what the filters need: its skill requirements (the agents' reading if they read
   it, else the rules', as matching does) and, for the caller, their saved match category.
2. **Text** (`q`): split into words with the skill list's normalizer (M4.2: accents and
   case ignored, so "developpeur" finds "Développeur"). Every word must start a word in the
   posting's title, organization, location or text, or in the names (en / fr / ar) of
   the skills it asks for. That last part is how an Arabic search term finds postings,
   which are written in English or French.
3. **Filters**, all combined: `skill` (the posting asks for it or a skill below it in the
   skill list: "databases" finds a PostgreSQL requirement), `location` (words of the
   location), `work_mode` (remote / hybrid / on_site, read from the location),
   `kind`, `language` (the posting's), `category` (the caller's own match).
4. Newest first, then by title; `page` (from 1) of `page_size`.

Done in Python over all postings: simple, and fast for the hundreds of postings M13
plans. Thousands would call for the database's full-text search (T-359).
"""

import uuid
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Match, Opportunity, OpportunityRequirement, Skill, SkillRelation, User
from app.opportunities.visibility import visible
from app.services.opportunities import OpportunitySummary
from app.skills.normalize import normalize

WorkMode = Literal["remote", "hybrid", "on_site"]
REMOTE_WORDS = {"remote", "teletravail", "distance", "عن", "بعد"}
HYBRID_WORDS = {"hybrid", "hybride"}


class SearchItem(OpportunitySummary):
    work_mode: WorkMode
    category: str | None
    """The caller's match category for this posting, if they've been matched with it."""


class SearchResult(BaseModel):
    items: list[SearchItem]
    total: int
    page: int
    page_size: int


class SearchFilters(BaseModel):
    q: str | None = None
    skill: str | None = None
    location: str | None = None
    work_mode: WorkMode | None = None
    kind: str | None = None
    language: str | None = None
    category: str | None = None


def search_opportunities(
    session: Session, user: User, filters: SearchFilters, *, page: int, page_size: int
) -> SearchResult:
    postings = list(
        session.scalars(
            select(Opportunity)
            .where(visible())
            .order_by(Opportunity.posted_on.desc().nulls_last(), Opportunity.title)
        )
    )
    skills_of = _skills_of(session)
    names = _skill_names(session)
    categories = {
        m.opportunity_id: m.category
        for m in session.scalars(select(Match).where(Match.user_id == user.id))
    }
    wanted_skills = _with_children(session, filters.skill) if filters.skill else None
    words = normalize(filters.q).split() if filters.q else []
    place = normalize(filters.location).split() if filters.location else []

    found: list[SearchItem] = []
    for posting in postings:
        asked = skills_of.get(posting.id, set())
        mode = work_mode(posting.location)
        category = categories.get(posting.id)
        if wanted_skills is not None and not asked & wanted_skills:
            continue
        if filters.work_mode and mode != filters.work_mode:
            continue
        if filters.kind and posting.kind != filters.kind:
            continue
        if filters.language and posting.language != filters.language:
            continue
        if filters.category and category != filters.category:
            continue
        if place and not set(place) <= set(normalize(posting.location or "").split()):
            continue
        if words and not _has_words(posting, asked, names, words):
            continue
        found.append(
            SearchItem(
                **OpportunitySummary.model_validate(posting).model_dump(),
                work_mode=mode,
                category=category,
            )
        )
    start = (page - 1) * page_size
    return SearchResult(
        items=found[start : start + page_size], total=len(found), page=page, page_size=page_size
    )


def work_mode(location: str | None) -> WorkMode:
    """Read from the location's words: "Remote" / « télétravail » / «عن بعد» → remote,
    "(hybrid)" → hybrid, anything else → on site."""
    found = set(normalize(location or "").split())
    if found & REMOTE_WORDS and not found & HYBRID_WORDS:
        return "remote"
    if found & HYBRID_WORDS:
        return "hybrid"
    return "on_site"


def _has_words(
    posting: Opportunity, asked: set[str], names: dict[str, str], words: list[str]
) -> bool:
    text = " ".join(
        [posting.title, posting.organization, posting.location or "", posting.description]
        + [names.get(skill_id, "") for skill_id in asked]
    )
    haystack = f" {normalize(text)}"
    return all(f" {word}" in haystack for word in words)  # each word starts a word


def _skills_of(session: Session) -> dict[uuid.UUID, set[str]]:
    """Each posting's required skills: the agents' set if they read it, else the rules'."""
    by_system: dict[uuid.UUID, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in session.scalars(
        select(OpportunityRequirement).where(
            OpportunityRequirement.kind == "skill", OpportunityRequirement.skill_id.is_not(None)
        )
    ):
        by_system[row.opportunity_id][row.produced_by].add(str(row.skill_id))
    return {
        posting_id: systems.get("multi_agent") or systems.get("rules", set())
        for posting_id, systems in by_system.items()
    }


def _skill_names(session: Session) -> dict[str, str]:
    """Skill id → its names in all three languages, in one string."""
    return {
        s.id: " ".join(filter(None, [s.name_en, s.name_fr, s.name_ar]))
        for s in session.scalars(select(Skill))
    }


def _with_children(session: Session, skill_id: str) -> set[str]:
    """The skill and every skill below it (postgresql under sql under databases)."""
    children: dict[str, set[str]] = defaultdict(set)
    for relation in session.scalars(select(SkillRelation)):
        children[relation.parent_id].add(relation.child_id)
    out, todo = {skill_id}, [skill_id]
    while todo:
        for child in children[todo.pop()] - out:
            out.add(child)
            todo.append(child)
    return out
