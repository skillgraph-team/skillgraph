"""Matches between a user and the postings (M7.6): reading the inputs, matching with the
rules, saving a result, and reading results back for the API.

- `match_all_with_rules(session, user)` (System A): matches the user against every
  posting that has rule requirements, at once, and saves each result. A match the
  Matching Agent explained is kept while it's still true (`_keep_agent_match`, T-449)
  and in the user's language (T-450).
- The agents' match of one posting (System C) runs in the background:
  `match_opportunity_workflow` in app/services/matching_workflow.py, which saves its
  result with `save_match`.
- `list_matches`, `get_match`: the user's saved matches, strongest first, and one with
  its skills and the evidence each cites.

Both systems save the same shape in `matches.details` (`explained_by`, `level_fits`,
`skills`, `headline` / `explanation` / `next_step` or `rules_explanation`), so the
screens read one format. One row per user and posting: the latest result wins, except
that the rules never replace an agent's explanation that still holds.

What goes into matching: the user's skills with their evidence, **without hidden or
disputed skills** (evidence model §8), and the posting's requirements from the system's
own extractor (`multi_agent` falls back to the rules' set when the Opportunity Agent
hasn't read the posting). Nothing here changes the profile. Like the other services this
flushes but never commits.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import BaseModel, JsonValue
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.agents.evidence import EvidenceItem, rules_only
from app.agents.matching import (
    FinalSkill,
    MatchSkill,
    background_of,
    matching_context,
    rules_result,
)
from app.agents.profile import load_catalogue
from app.db.models import Evidence, Match, Opportunity, Skill, SkillRelation, User
from app.db.values import Language, SourceLanguage, System
from app.opportunities.requirements import (
    ExperienceRequirement,
    PostingRequirements,
    QualificationRequirement,
    SkillRequirement,
)
from app.opportunities.visibility import is_visible, visible
from app.services.assessments import recommendable_self_tests
from app.services.match_basis import MatchBasis, match_basis
from app.services.opportunities import (
    OpportunityNotFoundError,
    OpportunitySummary,
    RequirementView,
    requirements_by_posting,
    requirements_of,
)
from app.services.skill_profile import list_skills
from app.skills.gaps import analyse_gaps
from app.skills.posting_match import ProfileSkill, match_posting, parents_of

CATEGORY_ORDER = {"strong": 0, "partial": 1, "weak": 2}
SkillCatalogueNames = dict[str, dict[str, str]]
"""Skill id -> its names in en / fr / ar."""
TOP = 3
"""Skills named per list in a match summary (matched, and missing or to strengthen)."""


class MatchNotFoundError(Exception):
    """No saved match of this user for this posting."""

    code = "not_found"


class NoRequirementsError(Exception):
    """The posting has no requirements yet (run app.opportunities.extract)."""

    code = "no_requirements"


# --- inputs --------------------------------------------------------------------------------


class PostingForMatching(BaseModel):
    id: uuid.UUID
    title: str
    text: str
    requirements: PostingRequirements
    read_by: System
    """The system whose requirements these are."""


def profile_for_matching(session: Session, user: User) -> list[MatchSkill]:
    """The user's skills with their evidence, hidden and disputed ones left out."""
    out = []
    for skill in list_skills(session, user):
        if skill.hidden or skill.disputed:
            continue
        items = [
            EvidenceItem(
                evidence_id=str(e.id),
                source_id=str(e.source_id) if e.source_id else None,
                type=e.type,
                quote=e.quote,
                language=e.language,
                location=e.location,
            )
            for e in skill.evidence
        ]
        # Agents never re-judge self-test or assessment results (D-040), nor a
        # certificate whose credential link was checked (D-043): the skill's status
        # already counts them.
        evidence = [item for item in items if not rules_only(item)]
        out.append(
            MatchSkill(
                skill_id=skill.skill_id,
                status=skill.status,
                confidence=skill.confidence,
                evidence=evidence,
            )
        )
    return out


def posting_for_matching(
    session: Session, opportunity_id: uuid.UUID, system: System
) -> PostingForMatching:
    """Raises `OpportunityNotFoundError` (also for a posting students may not see, M13.3),
    or `NoRequirementsError` if no system has read the posting's requirements."""
    row = session.get(Opportunity, opportunity_id)
    if row is None or not is_visible(row):
        raise OpportunityNotFoundError
    posting = _for_matching(row, requirements_of(session, opportunity_id), system)
    if posting is None:
        raise NoRequirementsError
    return posting


def postings_for_matching(session: Session, system: System) -> list[PostingForMatching]:
    """Every visible posting with requirements, by title, in two queries (T-451)."""
    rows = session.scalars(
        select(Opportunity).where(visible()).order_by(Opportunity.title, Opportunity.id)
    ).all()
    requirements = requirements_by_posting(session, [row.id for row in rows])
    found = (_for_matching(row, requirements[row.id], system) for row in rows)
    return [posting for posting in found if posting is not None]


def _for_matching(
    row: Opportunity, requirements: Sequence[RequirementView], system: System
) -> PostingForMatching | None:
    """The posting with `system`'s requirements, else the rules'; None if it has neither."""
    read_by: System = system if any(r.produced_by == system for r in requirements) else "rules"
    rows = [r for r in requirements if r.produced_by == read_by]
    if not rows:
        return None
    skills, experience, qualifications = [], [], []
    for r in rows:
        if r.kind == "skill" and r.skill_id:
            skills.append(
                SkillRequirement(skill_id=r.skill_id, importance=r.importance, raw_text=r.raw_text)
            )
        elif r.kind == "experience":
            experience.append(
                ExperienceRequirement(
                    importance=r.importance, raw_text=r.raw_text, min_years=r.min_years
                )
            )
        elif r.kind == "qualification":
            qualifications.append(
                QualificationRequirement(importance=r.importance, raw_text=r.raw_text)
            )
    return PostingForMatching(
        id=row.id,
        title=row.title,
        text=row.description,
        requirements=PostingRequirements(
            skills=skills, experience=experience, qualifications=qualifications
        ),
        read_by=read_by,
    )


def skill_parents(session: Session) -> dict[str, set[str]]:
    relations = session.execute(select(SkillRelation.child_id, SkillRelation.parent_id)).all()
    return parents_of((child, parent) for child, parent in relations)


# --- System A: the rules, for every posting -------------------------------------------------


def match_all_with_rules(session: Session, user: User) -> list["MatchSummary"]:
    skills = profile_for_matching(session, user)
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence) for s in skills
    ]
    by_id = {s.skill_id: s for s in skills}
    parents = skill_parents(session)
    catalogue = load_catalogue(session)
    saved = {m.opportunity_id: m for m in session.scalars(_matches_of(user))}
    explained = {
        opportunity_id
        for opportunity_id, m in saved.items()
        if m.produced_by == "multi_agent"
        and m.details.get("explained_by") == "agent"
        and m.language == user.preferred_language  # else the sentences can't be read
    }

    def compare(posting: PostingForMatching) -> _RulesMatch:
        rules = match_posting(profile, posting.requirements, parents=parents)
        context = matching_context(
            title=posting.title,
            text=posting.text,
            rules=rules,
            requirements=posting.requirements,
            skills=by_id,
            catalogue=catalogue,
            background=background_of(skills),
        )
        return _RulesMatch(posting.requirements, rules.score, rules_result(rules, context))

    kept = {
        posting.id
        for posting in (postings_for_matching(session, "multi_agent") if explained else [])
        if posting.id in explained and _keep_agent_match(saved[posting.id], compare(posting))
    }
    for posting in postings_for_matching(session, "rules"):
        if posting.id in kept:
            continue
        row = saved.get(posting.id) or Match(user_id=user.id, opportunity_id=posting.id)
        session.add(row)
        new = compare(posting)
        _fill(
            row,
            result=new.result,
            requirements=new.requirements,
            score=new.score,
            produced_by="rules",
            language=user.preferred_language,  # type: ignore[arg-type]
        )
    session.flush()  # every match at once
    return list_matches(session, user)


def _matches_of(user: User) -> Select[Match]:
    return select(Match).where(Match.user_id == user.id)


@dataclass(frozen=True)
class _RulesMatch:
    requirements: PostingRequirements
    score: float | None
    result: dict[str, JsonValue]


def _keep_agent_match(match: Match, now: _RulesMatch) -> bool:
    """Whether the agent's match still holds: the posting asks for the same skills, and the
    profile has the same status and confidence for each. If so, its evidence links are
    brought up to date (a rebuild saves the same evidence under new ids)."""

    def facts(skill: Mapping[str, Any]) -> tuple[Any, ...]:
        return tuple(
            skill.get(k) for k in ("skill_id", "importance", "via", "status", "confidence")
        )

    current = [FinalSkill.model_validate(s).model_dump() for s in now.result["skills"]]  # type: ignore[union-attr]
    saved = match.details["skills"]
    if {facts(s) for s in saved} != {facts(s) for s in current}:
        return False
    evidence = {s["skill_id"]: s["evidence_id"] for s in current}
    match.details = match.details | {
        "skills": [
            s | {"evidence_id": evidence[s["skill_id"]]} if s.get("evidence_id") else s
            for s in saved
        ]
    }
    return True


# --- saving --------------------------------------------------------------------------------


def save_match(
    session: Session,
    user_id: uuid.UUID,
    opportunity_id: uuid.UUID,
    *,
    result: Mapping[str, JsonValue],
    requirements: PostingRequirements,
    score: float | None,
    produced_by: System,
    language: Language,
    agent_run_id: uuid.UUID | None = None,
    recommendations: Sequence[Mapping[str, Any]] = (),
) -> Match:
    """Replaces the user's match for this posting. `result`: the Matching Agent's checked
    answer or `rules_result` (app/agents/matching.py); each skill gets the posting's
    words (`raw_text`) added, so the screen can quote them. The gap analysis (M8.1,
    app/skills/gaps.py) is saved with it in `matches.gaps`, most important first.
    `recommendations`: the next steps for those gaps (M8.2), saved by "Find internships"
    (M8.3); a match saved without them clears the old ones, which were about old gaps."""
    row = session.scalars(
        select(Match).where(Match.user_id == user_id, Match.opportunity_id == opportunity_id)
    ).one_or_none()
    if row is None:
        row = Match(user_id=user_id, opportunity_id=opportunity_id)
        session.add(row)
    _fill(
        row,
        result=result,
        requirements=requirements,
        score=score,
        produced_by=produced_by,
        language=language,
        agent_run_id=agent_run_id,
        recommendations=recommendations,
    )
    session.flush()
    return row


def _fill(
    row: Match,
    *,
    result: Mapping[str, JsonValue],
    requirements: PostingRequirements,
    score: float | None,
    produced_by: System,
    language: Language,
    agent_run_id: uuid.UUID | None = None,
    recommendations: Sequence[Mapping[str, Any]] = (),
) -> None:
    """Writes a result into the match's row (see `save_match`)."""
    raw_text = {r.skill_id: r.raw_text for r in requirements.skills}
    skills = []
    for s in result["skills"]:  # type: ignore[union-attr]
        assert isinstance(s, dict)
        skills.append(s | {"raw_text": raw_text.get(str(s["skill_id"]), "")})
    details: dict[str, Any] = {
        key: result.get(key)
        for key in (
            "explained_by",
            "level_fits",
            "headline",
            "explanation",
            "next_step",
            "rules_explanation",
            "corrections",
        )
    }
    details["skills"] = skills
    row.produced_by = produced_by
    row.agent_run_id = agent_run_id
    row.score = score
    row.category = str(result["category"])
    row.details = details
    analysis = analyse_gaps([FinalSkill.model_validate(s) for s in skills], raw_text=raw_text)
    row.gaps = [g.model_dump(mode="json") for g in analysis.gaps()]
    row.recommendations = [dict(r) for r in recommendations]
    row.language = language


# --- reading -------------------------------------------------------------------------------


class SkillName(BaseModel):
    skill_id: str
    names: dict[str, str]
    """{"en": ..., "fr": ..., "ar": ...}."""


class CitedEvidence(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID | None
    type: str
    quote: str
    """As written, in its own language."""
    language: SourceLanguage


class MatchedSkillView(SkillName):
    importance: str
    group: str
    """`matched`, `to_strengthen`, `missing` or `covered_by_alternative`."""
    raw_text: str
    """The posting's words asking for it."""
    via: str | None
    """The narrower skill of the profile that covers it (e.g. postgresql for sql)."""
    via_names: dict[str, str] | None
    alternative_id: str | None
    evidence: CitedEvidence | None
    """The piece cited for it; None for a missing skill, or if the piece was removed."""


class MatchSummary(BaseModel):
    opportunity: OpportunitySummary
    posting_closed: bool
    """The posting expired or was withdrawn since (M13.5): the match stays, labeled
    closed, without the link to apply (`opportunity.url` is null)."""
    category: str
    score: float | None
    produced_by: str
    explained_by: str
    """`agent`: the sentences are the Matching Agent's; `rules`: show the codes."""
    headline: str | None
    required_matched: int
    required_total: int
    top_matched: list[SkillName]
    top_gaps: list[SkillName]
    """Required skills missing or to strengthen, at most `TOP`."""
    self_described_only: bool
    """The required skills it matches rest only on what the student describes (the CV, or typed in
    the app), though code could show at least one (M18.5, D-048, D-051). From the evidence as it
    is now; never changes the score or category."""
    agent_run_id: uuid.UUID | None
    language: str
    updated_at: datetime


class GapView(SkillName):
    """One gap (app/skills/gaps.py), most important first: `priority` 1 is the first."""

    priority: int
    importance: str
    kind: str
    """`missing` or `weak` (shown as "to strengthen")."""
    raw_text: str
    status: str | None
    confidence: str | None


class MatchDetail(MatchSummary):
    level_fits: str | None
    explanation: str | None
    next_step: str | None
    rules_explanation: list[dict[str, Any]] | None
    """The rules' explanation codes (T-263), for `explained_by: "rules"`."""
    skills: list[MatchedSkillView]
    gaps: list[GapView]
    """Missing and weak skills, most important first (M8.1)."""
    recommendations: list[dict[str, Any]]
    """Next steps for the gaps (M8.2, `FinalRecommendation`), in the gaps' order; empty
    until "Find internships" (M8.3) matched this posting. Each has `self_test_id`: the
    skill's self-test when the user can take it and hasn't passed it (M11.10)."""


def list_matches(session: Session, user: User) -> list[MatchSummary]:
    rows = session.execute(
        select(Match, Opportunity)
        .join(Opportunity, Opportunity.id == Match.opportunity_id)
        .where(Match.user_id == user.id)
    ).all()
    names = _names(session)
    basis = match_basis(session, user)
    out = [_summary(match, opportunity, names, basis) for match, opportunity in rows]
    return sorted(
        out,
        key=lambda m: (CATEGORY_ORDER.get(m.category, 9), -(m.score or 0), m.opportunity.title),
    )


def get_match(session: Session, user: User, opportunity_id: uuid.UUID) -> MatchDetail:
    row = session.execute(
        select(Match, Opportunity)
        .join(Opportunity, Opportunity.id == Match.opportunity_id)
        .where(Match.user_id == user.id, Match.opportunity_id == opportunity_id)
    ).one_or_none()
    if row is None:
        raise MatchNotFoundError
    match, opportunity = row
    names = _names(session)
    details = match.details
    self_tests = recommendable_self_tests(session, user)
    cited_ids = [uuid.UUID(s["evidence_id"]) for s in details["skills"] if s.get("evidence_id")]
    evidence = {
        e.id: e
        for e in session.scalars(
            select(Evidence).where(Evidence.id.in_(cited_ids), Evidence.user_id == user.id)
        )
    }
    skills = []
    for s in details["skills"]:
        piece = evidence.get(uuid.UUID(s["evidence_id"])) if s.get("evidence_id") else None
        skills.append(
            MatchedSkillView(
                **_name(s["skill_id"], names).model_dump(),
                importance=s["importance"],
                group=s["group"],
                raw_text=s.get("raw_text", ""),
                via=s.get("via"),
                via_names=_name(s["via"], names).names if s.get("via") else None,
                alternative_id=s.get("alternative_id"),
                evidence=CitedEvidence(
                    id=piece.id,
                    source_id=piece.source_id,
                    type=piece.type,
                    quote=piece.quote,
                    language=piece.language,
                )
                if piece
                else None,
            )
        )
    return MatchDetail(
        **_summary(match, opportunity, names, match_basis(session, user)).model_dump(),
        level_fits=details.get("level_fits"),
        explanation=details.get("explanation"),
        next_step=details.get("next_step"),
        rules_explanation=details.get("rules_explanation"),
        skills=skills,
        gaps=[
            GapView(
                **_name(g["skill_id"], names).model_dump(),
                priority=g["priority"],
                importance=g["importance"],
                kind=g["kind"],
                raw_text=g["raw_text"],
                status=g.get("status"),
                confidence=g.get("confidence"),
            )
            for g in match.gaps
        ],
        recommendations=[
            {**r, "self_test_id": _str_or_none(self_tests.get(r.get("skill_id", "")))}
            for r in match.recommendations
        ],
    )


def _str_or_none(value: uuid.UUID | None) -> str | None:
    return str(value) if value else None


def _summary(
    match: Match, opportunity: Opportunity, names: SkillCatalogueNames, basis: MatchBasis
) -> MatchSummary:
    skills = match.details.get("skills", [])
    required = [s for s in skills if s["importance"] == "required"]
    covered = ("matched", "covered_by_alternative")
    closed = not is_visible(opportunity)
    summary = OpportunitySummary.model_validate(opportunity)
    return MatchSummary(
        opportunity=summary.model_copy(update={"url": None}) if closed else summary,
        posting_closed=closed,
        category=match.category or "weak",
        score=match.score,
        produced_by=match.produced_by,
        explained_by=match.details.get("explained_by") or "rules",
        headline=match.details.get("headline"),
        required_matched=sum(1 for s in required if s["group"] in covered),
        required_total=len(required),
        top_matched=[_name(s["skill_id"], names) for s in required if s["group"] == "matched"][
            :TOP
        ],
        top_gaps=[_name(s["skill_id"], names) for s in required if s["group"] not in covered][:TOP],
        self_described_only=basis.self_described_only(match),
        agent_run_id=match.agent_run_id,
        language=match.language,
        updated_at=match.updated_at,
    )


def skill_names(session: Session) -> SkillCatalogueNames:
    """Every skill's names in en / fr / ar (the report, M8.4)."""
    return _names(session)


def _names(session: Session) -> SkillCatalogueNames:
    return {
        s.id: {"en": s.name_en, "fr": s.name_fr or s.name_en, "ar": s.name_ar or s.name_en}
        for s in session.scalars(select(Skill))
    }


def _name(skill_id: str, names: SkillCatalogueNames) -> SkillName:
    default = {"en": skill_id, "fr": skill_id, "ar": skill_id}
    return SkillName(skill_id=skill_id, names=names.get(skill_id, default))
