"""Tests for the single agent of System B (M8.5): its prompt holds the four specialists'
prompts unchanged, and `check_single` passes each part of its one answer through
System C's own checks. No LLM: answers are written here.

- Requirements: a quote not in the posting is dropped; if no skill is left, the rules'
  reading is used.
- Re-checks: only weak required skills are re-checked; the evidence rules compute the
  new status, and the match uses it.
- Match: a skill can't move up from the rules' group.
- Next steps: a resource not offered for that gap is dropped, a gap left out gets the
  rules' recommendation.
- The rules' fallback has every part and no sentences.
"""

from app.agents.development import DEVELOPMENT_PROMPT, Recommendation
from app.agents.evidence import EVIDENCE_PROMPT, EvidenceItem, LinkJudgement
from app.agents.matching import MATCHING_PROMPT, MatchingAnswer, MatchSkill
from app.agents.opportunity import OPPORTUNITY_PROMPT
from app.agents.profile import catalogue_from_taxonomy
from app.agents.single import (
    SINGLE_PROMPT,
    SingleAnswer,
    SingleResult,
    SkillRecheck,
    check_single,
    rules_single_result,
    single_context,
)
from app.opportunities.requirements import PostingRequirements, SkillRequirement
from app.skills.resources import read_resources
from app.skills.taxonomy import read_taxonomy

CATALOGUE = catalogue_from_taxonomy(read_taxonomy())
RESOURCES = read_resources()
TEXT = "Required: Python and Git. Docker is a plus."
LIST = EvidenceItem(
    evidence_id="e1", source_id="cv", type="cv_skills_list", quote="Python, Git", language="en"
)
PROJECT = EvidenceItem(
    evidence_id="e2", source_id="cv", type="cv_project",
    quote="Built a REST API in Python.", language="en",
)  # fmt: skip
PYTHON = MatchSkill(skill_id="python", status="demonstrated", confidence="high",
                    evidence=[PROJECT, LIST])  # fmt: skip
GIT_HINT = MatchSkill(skill_id="git", status="unverified", confidence="low", evidence=[LIST])
SKILLS = [PYTHON, GIT_HINT]


def reqs(*items: tuple[str, str, str]) -> PostingRequirements:
    return PostingRequirements(
        skills=[SkillRequirement(skill_id=s, importance=i, raw_text=t) for s, i, t in items],  # type: ignore[arg-type]
        experience=[],
        qualifications=[],
    )


RULES_READING = reqs(("python", "required", "Python"), ("git", "required", "Git"))
AGENT_READING = reqs(
    ("python", "required", "Python"),
    ("git", "required", "Git"),
    ("docker", "nice_to_have", "Docker is a plus."),
)


def match(*verdicts: tuple[str, str], category: str = "partial") -> MatchingAnswer:
    return MatchingAnswer.model_validate(
        {
            "skills": [{"skill_id": s, "group": g} for s, g in verdicts],
            "category": category,
            "level_fits": "unknown",
            "headline": "Your CV shows Python, which this posting asks for.",
            "explanation": "Matched: Python, shown in your API project.",
            "next_step": "Add a small Docker setup to your API project.",
        }
    )


def rec(skill_id: str, *resource_ids: str) -> Recommendation:
    return Recommendation(
        skill_id=skill_id,
        project_idea="Package your API project so it runs with one command.",
        how_to_show="Describe the setup in the project's README.",
        resource_ids=list(resource_ids),
    )


def check(answer: SingleAnswer, rules_reading: PostingRequirements = RULES_READING) -> SingleResult:
    return check_single(
        answer,
        title="Backend intern",
        text=TEXT,
        rules_requirements=rules_reading,
        skills=SKILLS,
        parents={},
        catalogue=CATALOGUE,
        language="en",
        resources=RESOURCES,
    )


def answer(**fields: object) -> SingleAnswer:
    base: dict[str, object] = {
        "requirements": AGENT_READING,
        "rechecks": [],
        "match": match(("python", "matched"), ("git", "to_strengthen"), ("docker", "missing")),
        "recommendations": [],
    }
    return SingleAnswer.model_validate(base | fields)


def test_the_prompt_holds_the_four_specialists_prompts_unchanged() -> None:
    for prompt in (OPPORTUNITY_PROMPT, EVIDENCE_PROMPT, MATCHING_PROMPT, DEVELOPMENT_PROMPT):
        assert prompt in SINGLE_PROMPT
    assert SINGLE_PROMPT.index(OPPORTUNITY_PROMPT) < SINGLE_PROMPT.index(DEVELOPMENT_PROMPT)


def test_the_context_has_what_each_specialist_gets() -> None:
    context = single_context(
        title="Backend intern", text=TEXT, requirements=RULES_READING, skills=SKILLS,
        parents={}, catalogue=CATALOGUE, language="fr", resources=RESOURCES,
    )  # fmt: skip
    assert context["posting"] == {"title": "Backend intern", "text": TEXT}
    assert "python: Python" in context["skill_list"]  # type: ignore[operator]
    groups = {r["skill_id"]: r["rules_group"] for r in context["requirements"]}  # type: ignore[index,union-attr]
    assert groups == {"python": "matched", "git": "to_strengthen"}
    profile = {s["skill_id"]: s for s in context["profile"]}  # type: ignore[index,union-attr]
    assert [e["evidence_id"] for e in profile["git"]["evidence"]] == ["e1"]  # all of a weak skill's
    git_resources = context["resources"]["git"]  # type: ignore[index,call-overload]
    assert git_resources[0]["language"] == "fr"  # the user's language first
    assert all("url" not in r for r in git_resources)  # never a link


def test_a_requirement_quote_not_in_the_posting_is_dropped() -> None:
    reading = reqs(("python", "required", "Python"), ("java", "required", "Java"))
    result = check(answer(requirements=reading, match=match(("python", "matched"))))
    assert result.requirements_by == "single_agent"
    assert [r.skill_id for r in result.requirements.skills] == ["python"]


def test_no_requirement_left_falls_back_to_the_rules_reading() -> None:
    result = check(answer(requirements=reqs(("java", "required", "Java"))))
    assert result.requirements_by == "rules"
    assert result.requirements == RULES_READING


def test_a_weak_required_skill_is_rechecked_and_the_match_uses_it() -> None:
    supports = LinkJudgement(evidence_id="e1", judgement="supports", reason_code="named_in_list")
    judged = SkillRecheck(skill_id="git", judgements=[supports])
    result = check(answer(rechecks=[judged]))
    assert [(r.skill_id, r.before_status, r.after_status) for r in result.rechecked] == [
        ("git", "unverified", "claimed")
    ]
    groups = {s["skill_id"]: s["group"] for s in result.match["skills"]}
    assert groups["git"] == "to_strengthen"  # the agent lowered it; allowed
    assert result.match["explained_by"] == "agent"


def test_a_recheck_of_a_strong_skill_is_ignored() -> None:
    weak = LinkJudgement(evidence_id="e2", judgement="weak", reason_code="vague_mention")
    judged = SkillRecheck(skill_id="python", judgements=[weak])
    result = check(answer(rechecks=[judged]))
    assert result.rechecked == []
    assert result.ignored_rechecks == ["python"]


def test_a_skill_cant_move_up_from_the_rules_group() -> None:
    result = check(answer(match=match(("python", "matched"), ("git", "matched"),
                                      ("docker", "matched"), category="strong")))  # fmt: skip
    groups = {s["skill_id"]: s["group"] for s in result.match["skills"]}
    assert groups == {"python": "matched", "git": "to_strengthen", "docker": "missing"}
    assert result.match["category"] == "partial"
    whys = {c["why"] for c in result.match["corrections"]}
    assert {"upgrade_not_allowed", "category_capped"} <= whys


def test_next_steps_keep_only_offered_resources_and_cover_every_gap() -> None:
    git_offered = next(r.id for r in RESOURCES if r.skill_id == "git")
    result = check(answer(recommendations=[rec("git", git_offered, "r99999")]))
    assert [g.skill_id for g in result.gaps] == ["git", "docker"]
    by_skill = {r.skill_id: r for r in result.recommendations}
    assert [r.id for r in by_skill["git"].resources] == [git_offered]
    assert by_skill["git"].written_by == "agent"
    assert by_skill["docker"].written_by == "rules"  # left out by the agent
    whys = {c["why"] for c in result.recommendation_corrections}
    assert whys == {"resource_not_offered", "not_given"}


def test_the_rules_fallback_has_every_part_and_no_sentences() -> None:
    result = rules_single_result(
        title="Backend intern", text=TEXT, rules_requirements=RULES_READING, skills=SKILLS,
        parents={}, catalogue=CATALOGUE, language="en", resources=RESOURCES,
    )  # fmt: skip
    assert result.requirements_by == "rules"
    assert result.match["explained_by"] == "rules"
    assert result.match["headline"] is None
    assert [g.skill_id for g in result.gaps] == ["git"]
    assert [(r.skill_id, r.written_by, r.project_idea) for r in result.recommendations] == [
        ("git", "rules", None)
    ]
