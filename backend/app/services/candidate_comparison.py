"""Comparing 2–5 candidates against one posting, for an employer (M14.4, D-025,
docs/design/sharing.md, docs/design/match-explanations.md).

`compare(user, org_id, posting_id, codes, language, provider, secret)`, step by step:
1. The caller must be a member of a verified employer (`require_employer`, M14.3); the
   organization's daily card limit applies. Each code must still resolve to a student
   who shares their profile (`CandidateNotFoundError` otherwise). The posting must be
   one students can see (`OpportunityNotFoundError`).
2. For each candidate, in the order given (no ranking: the employer compares):
   a. Their shown skills (hidden and disputed left out). **The agent never sees a
      quote**: each piece of evidence becomes a summary ("github_repo, 2026-05") at
      `skills_with_evidence`, and a `skills` candidate's skills come with no evidence at all. A
      demonstrated skill that only the candidate describes is marked as such, if their consent
      covers it (`shown_skills`, D-051). Background is their studies only (degree, field), never
      CV lines.
   b. The rules match first (`match_posting`), then the Matching Agent (M7.5) explains,
      told `"audience": "employer"` (its prompt then writes about "the candidate",
      without verdicts or personal traits). A failed agent step falls back to the
      rules' explanation codes, as in the student's own matching.
   c. **Guardrails** (`comparison_problems`): if the headline, explanation or next step
      gives a hiring verdict, mentions a personal trait or quotes anything, the agent's
      text is dropped and the rules' explanation is shown (`explained_by: "rules"`, the
      problem codes in `guardrails`). The same when it calls a marked skill shown without
      saying that the candidate describes it (`calls_it_shown`, code `self_described`).
   d. A summary row: matched, covered by an alternative, to strengthen, missing, by
      skill name, with the status and `self_described`; no evidence ids.
3. Audit: one `profile_viewed` per candidate (details: code, posting).

Agents never touch the database; this service reads, runs them and writes the audit.
Flushes but never commits.
"""

import uuid
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, JsonValue
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.comparison_guardrails import calls_it_shown, comparison_problems
from app.agents.evidence import EvidenceItem
from app.agents.matching import MatchSkill, matching_context, matching_runner, rules_result
from app.agents.profile import load_catalogue
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import Plan, PlanStep, run_plan
from app.db.models import Education, Evidence, Opportunity, Profile, User
from app.db.values import Language, SharingLevel, Status
from app.llm.types import Provider
from app.services import audit
from app.services.candidates import (
    VIEWS_PER_DAY,
    check_limit,
    evidence_kind,
    require_employer,
    resolve,
    shown_skills,
)
from app.services.matches import (
    SkillCatalogueNames,
    posting_for_matching,
    skill_names,
    skill_parents,
)
from app.services.matching_workflow import LIMITS
from app.services.sharing import sharing_level_of
from app.skills.posting_match import ProfileSkill, match_posting

TEXT_FIELDS = ("headline", "explanation", "next_step")


class ComparedSkill(BaseModel):
    skill_id: str
    names: dict[str, str]
    importance: str
    status: Status | None
    """The candidate's status for it (or for the narrower skill that covers it); None when
    it's missing."""
    self_described: bool | None
    """As on the card (`CandidateSkill.self_described`); None also when it's missing."""


class ComparedCandidate(BaseModel):
    code: str
    level: SharingLevel
    category: str
    level_fits: str | None
    explained_by: str
    """`agent`: the Matching Agent's text passed the guardrails; `rules`: show the codes."""
    headline: str | None
    explanation: str | None
    next_step: str | None
    rules_explanation: list[dict[str, Any]]
    matched: list[ComparedSkill]
    covered_by_alternative: list[ComparedSkill]
    to_strengthen: list[ComparedSkill]
    missing: list[ComparedSkill]
    guardrails: list[str]
    """Why the agent's text was dropped (`verdict`, `personal_trait`, `quote`,
    `self_described`), if it was."""


class PostingRef(BaseModel):
    id: uuid.UUID
    title: str
    organization: str


class Comparison(BaseModel):
    posting: PostingRef
    candidates: list[ComparedCandidate]


def compare(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    posting_id: uuid.UUID,
    codes: list[str],
    *,
    language: Language,
    provider: Provider,
    secret: str,
) -> Comparison:
    require_employer(session, user, org_id)
    check_limit(session, org_id, "profile_viewed", timedelta(days=1), VIEWS_PER_DAY,
                adding=len(codes))  # fmt: skip
    students = [(code, resolve(session, org_id, code, secret=secret)) for code in codes]
    posting = posting_for_matching(session, posting_id, "multi_agent")
    row = session.get_one(Opportunity, posting_id)
    catalogue = load_catalogue(session)
    parents = skill_parents(session)
    names = skill_names(session)

    compared = []
    for code, student_id in students:
        level = sharing_level_of(session, student_id)
        skills = _agent_skills(session, student_id, level)
        rules = match_posting(
            [ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
             for s in skills.values()],
            posting.requirements,
            parents=parents,
        )  # fmt: skip
        context = matching_context(
            title=posting.title,
            text=posting.text,
            rules=rules,
            requirements=posting.requirements,
            skills=skills,
            catalogue=catalogue,
            background=_studies(session, student_id),
        )
        context["audience"] = "employer"
        result = _explain(context, language, provider) or rules_result(rules, context)
        problems = sorted(
            {p for f in TEXT_FIELDS if result.get(f) for p in comparison_problems(str(result[f]))}
        )
        if _calls_described_skills_shown(result, context, names):
            problems.append("self_described")
        if problems:
            result = rules_result(rules, context)
        compared.append(_row(code, level, result, problems, names, skills))
        details = {"code": code, "posting_id": str(posting_id)}
        audit.record(
            session, "profile_viewed", actor=user.id, organization=org_id, target=student_id,
            details=details,
        )  # fmt: skip
    return Comparison(
        posting=PostingRef(id=row.id, title=row.title, organization=row.organization),
        candidates=compared,
    )


def _agent_skills(
    session: Session, student_id: uuid.UUID, level: SharingLevel
) -> dict[str, MatchSkill]:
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
    return {
        s.skill_id: MatchSkill(
            skill_id=s.skill_id,
            status=s.status,
            confidence=s.confidence,
            self_described=s.self_described,
            evidence=[
                EvidenceItem(
                    evidence_id=str(e.id),
                    source_id=None,
                    type=e.type,
                    quote=f"{evidence_kind(e.type)}, {months[e.id]}",
                    language="other",
                )
                for e in s.evidence
                if e.id in months
            ],
        )
        for s in shown
    }


def _studies(session: Session, student_id: uuid.UUID) -> list[EvidenceItem]:
    rows = session.execute(
        select(Education.id, Education.degree, Education.field_of_study)
        .join(Profile, Profile.id == Education.profile_id)
        .where(Profile.user_id == student_id)
        .order_by(Education.position)
    ).all()
    return [
        EvidenceItem(
            evidence_id=f"studies-{n}",
            source_id=None,
            type="cv_education",
            quote=", ".join(part for part in (degree, field) if part),
            language="other",
        )
        for n, (_, degree, field) in enumerate(rows)
        if degree or field
    ]


def _explain(
    context: dict[str, JsonValue], language: Language, provider: Provider
) -> dict[str, JsonValue] | None:
    budget = RunBudget(LIMITS)
    explained = run_plan(
        Plan(
            steps=(
                PlanStep(
                    id="explain",
                    agent="matching",
                    task="explain_match",
                    expected_schema="match_explanation_v1",
                    context=context,
                    optional=True,  # a failed explanation falls back to the rules
                ),
            )
        ),
        context={},
        language=language,
        runners={"matching": matching_runner(budget.client(provider))},
        budget=budget,
    )
    return explained.results.get("explain")


def _calls_described_skills_shown(
    result: dict[str, JsonValue], context: dict[str, JsonValue], names: SkillCatalogueNames
) -> bool:
    """Whether the agent's text calls a skill the context marks (`only_candidate_describes`)
    shown. A skill goes by its own names and those of the narrower one that covers it."""
    described: set[str] = set()
    others: set[str] = set()
    requirements = context["requirements"]
    for item in requirements if isinstance(requirements, list) else []:
        if isinstance(item, dict):
            ids = [str(item[key]) for key in ("skill_id", "via") if item.get(key)]
            called = {name for i in ids for name in names.get(i, {"en": i}).values()}
            (described if item.get("only_candidate_describes") else others).update(called)
    return any(
        calls_it_shown(str(result[f]), described=described, others=others)
        for f in TEXT_FIELDS
        if result.get(f)
    )


def _row(
    code: str,
    level: SharingLevel,
    result: dict[str, JsonValue],
    problems: list[str],
    names: SkillCatalogueNames,
    profile: dict[str, MatchSkill],
) -> ComparedCandidate:
    groups: dict[str, list[ComparedSkill]] = {
        "matched": [], "covered_by_alternative": [], "to_strengthen": [], "missing": []
    }  # fmt: skip
    skills = result.get("skills")
    for skill in skills if isinstance(skills, list) else []:
        if not isinstance(skill, dict):
            continue
        skill_id = str(skill["skill_id"])
        covering = profile.get(str(skill.get("via") or skill_id))
        groups[str(skill["group"])].append(
            ComparedSkill(
                skill_id=skill_id,
                names=names.get(skill_id, {"en": skill_id, "fr": skill_id, "ar": skill_id}),
                importance=str(skill.get("importance", "required")),
                status=covering.status if covering else None,
                self_described=covering.self_described if covering else None,
            )
        )
    agent = result.get("explained_by") == "agent"
    codes = result.get("rules_explanation")
    return ComparedCandidate(
        code=code,
        level=level,
        category=str(result.get("category")),
        level_fits=str(result["level_fits"]) if result.get("level_fits") else None,
        explained_by="agent" if agent else "rules",
        headline=str(result["headline"]) if agent and result.get("headline") else None,
        explanation=str(result["explanation"]) if agent and result.get("explanation") else None,
        next_step=str(result["next_step"]) if agent and result.get("next_step") else None,
        rules_explanation=[c for c in codes if isinstance(c, dict)]
        if isinstance(codes, list)
        else [],
        guardrails=problems,
        **groups,
    )
