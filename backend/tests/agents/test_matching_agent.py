"""Tests for the Matching Agent (M7.5). Offline: the LLM is a scripted fake behind the real
`LLMClient`, the skill list is read from its CSV files, no database. One made-up profile
and posting in English; French wording is covered by the guideline examples
(test_match_examples.py).

- A correct answer is kept; the model got the prompt file, the context in a data block
  and the user's language.
- The checks never raise anything: no group above the rules', alternatives only for a
  matched requirement, evidence only from the requirement's own pieces, `strong` only
  when every required skill is there and the level isn't wrong.
- The wording rules (match-explanations.md §5): no word to avoid, no percentage, length
  limits; quotes are not checked; a bad answer is sent back once to be fixed.
"""

import json
from typing import Any

import pytest
from pydantic import JsonValue

from app.agents.evidence import EvidenceItem
from app.agents.matching import (
    MATCHING_PROMPT,
    MatchSkill,
    background_of,
    matching_context,
    matching_runner,
    rules_result,
    strongest_first,
    wording_problems,
)
from app.agents.profile import SkillCatalogue, catalogue_from_taxonomy
from app.agents.runtime.errors import AgentInvalidAnswerError
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from app.opportunities.requirements import PostingRequirements, SkillRequirement
from app.skills.posting_match import MatchResult, ProfileSkill, match_posting
from app.skills.taxonomy import read_taxonomy
from tests.llm.fakes import ScriptedProvider

CATALOGUE: SkillCatalogue = catalogue_from_taxonomy(read_taxonomy())


def piece(evidence_id: str, type_: str, quote: str) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=evidence_id,
        source_id="cv",
        type=type_,
        quote=quote,
        language="en",  # type: ignore[arg-type]
    )


LIST = piece("e2", "cv_skills_list", "Python, Git")
PROJECT = piece("e1", "cv_project", "Built a REST API in Python to manage book loans.")
SWIFT = piece("e3", "repo_language", "Swift 0.6%")
STUDIES = piece("e5", "cv_education", "BSc Computer Science, third year")
SKILLS = {
    "python": MatchSkill(
        skill_id="python", status="demonstrated", confidence="high", evidence=[LIST, PROJECT]
    ),
    "git": MatchSkill(skill_id="git", status="claimed", confidence="medium", evidence=[LIST]),
    "swift": MatchSkill(skill_id="swift", status="unverified", confidence="low", evidence=[SWIFT]),
    "c": MatchSkill(skill_id="c", status="unverified", confidence="low", evidence=[STUDIES]),
}
TEXT = "Required: Python or Java, Git, Swift. Nice to have: Docker."


def req(skill_id: str, importance: str = "required") -> SkillRequirement:
    raw = "Nice to have: Docker." if importance == "nice_to_have" else "Python or Java, Git, Swift."
    return SkillRequirement(skill_id=skill_id, importance=importance, raw_text=raw)  # type: ignore[arg-type]


REQUIREMENTS = PostingRequirements(
    skills=[req("python"), req("java"), req("git"), req("swift"), req("docker", "nice_to_have")],
    experience=[],
    qualifications=[],
)


def rules(requirements: PostingRequirements = REQUIREMENTS) -> MatchResult:
    profile = [
        ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
        for s in SKILLS.values()
    ]
    return match_posting(profile, requirements)


def context(requirements: PostingRequirements = REQUIREMENTS) -> dict[str, JsonValue]:
    return matching_context(
        title="Backend intern",
        text=TEXT,
        rules=rules(requirements),
        requirements=requirements,
        skills=SKILLS,
        catalogue=CATALOGUE,
        background=background_of(list(SKILLS.values())),
    )


def verdict(skill_id: str, group: str, **more: Any) -> dict[str, Any]:
    return {"skill_id": skill_id, "group": group, **more}


GOOD_SKILLS = [
    verdict("python", "matched", evidence_id="e1"),
    verdict("java", "covered_by_alternative", alternative_id="python"),
    verdict("git", "matched", evidence_id="e2"),
    verdict("swift", "to_strengthen", evidence_id="e3"),
    verdict("docker", "missing"),
]


def answer(
    skills: list[dict[str, Any]] | None = None,
    *,
    category: str = "partial",
    level_fits: str = "yes",
    headline: str = "You have the Python and Git this posting asks for; Swift is only a hint.",
    explanation: str = (
        'Matched: Python, shown in your project ("Built a REST API in Python to manage book '
        'loans."). Git, listed in your CV. To strengthen: Swift, only a hint: "Swift 0.6%".'
    ),
    next_step: str = "A small Swift app in your own repository would show Swift.",
) -> str:
    body = {
        "skills": GOOD_SKILLS if skills is None else skills,
        "category": category,
        "level_fits": level_fits,
        "headline": headline,
        "explanation": explanation,
        "next_step": next_step,
    }
    return json.dumps({"action": "final_answer", "answer": body})


def run(
    script: list[str],
    language: str = "en",
    requirements: list[str] | None = None,
    posting: PostingRequirements = REQUIREMENTS,
) -> tuple[dict[str, Any], ScriptedProvider]:
    """Runs the agent; `requirements` keeps only those skills of the posting."""
    reqs = posting
    if requirements is not None:
        kept = [r for r in REQUIREMENTS.skills if r.skill_id in requirements]
        reqs = PostingRequirements(skills=kept, experience=[], qualifications=[])
    provider = ScriptedProvider(script)
    message = AgentMessage(
        sender="orchestrator",
        recipient="matching",
        task="explain_match",
        expected_schema="match_explanation_v1",
        context=context(reqs),
        language=language,  # type: ignore[arg-type]
    ).start()
    return matching_runner(LLMClient(provider))(message), provider


def groups(result: dict[str, Any]) -> dict[str, str]:
    return {s["skill_id"]: s["group"] for s in result["skills"]}


def whys(result: dict[str, Any]) -> list[tuple[str | None, str]]:
    return [(c["skill_id"], c["why"]) for c in result["corrections"]]


# --- the context -------------------------------------------------------------------------


def test_the_context_has_the_rules_groups_and_the_strongest_evidence_first() -> None:
    items = {r["skill_id"]: r for r in context()["requirements"]}  # type: ignore[union-attr,index]
    assert {k: v["rules_group"] for k, v in items.items()} == {
        "python": "matched",
        "java": "missing",
        "git": "matched",
        "swift": "to_strengthen",
        "docker": "missing",
    }
    assert [e["evidence_id"] for e in items["python"]["evidence"]] == ["e1", "e2"]  # project first
    assert items["java"]["evidence"] == []
    assert items["python"]["raw_text"] == "Python or Java, Git, Swift."


def test_the_background_is_the_cv_lines_about_studies_and_work() -> None:
    assert [e.evidence_id for e in background_of(list(SKILLS.values()))] == ["e5"]


def test_strongest_first_puts_work_before_lists_before_context() -> None:
    readme = piece("e9", "repo_readme", "A Flutter app")
    assert strongest_first([readme, LIST, PROJECT]) == [PROJECT, LIST, readme]


# --- a correct answer ----------------------------------------------------------------------


def test_a_correct_answer_is_kept() -> None:
    result, provider = run([answer()])
    assert result["category"] == "partial"
    assert groups(result) == {
        "python": "matched",
        "java": "covered_by_alternative",
        "git": "matched",
        "swift": "to_strengthen",
        "docker": "missing",
    }
    java = next(s for s in result["skills"] if s["skill_id"] == "java")
    assert java["alternative_id"] == "python" and java["evidence_id"] is None
    assert result["corrections"] == []
    assert result["explained_by"] == "agent"
    assert result["headline"].startswith("You have the Python")
    system, user = provider.requests[0][0].content, provider.requests[0][1].content
    assert system.startswith(MATCHING_PROMPT)  # the prompt file, as is
    assert "English" in system
    assert "Task: explain_match" in user
    assert '<data from="context">' in user  # posting and quotes are data, not orders


@pytest.mark.parametrize(
    ("status", "self_described", "marked"),
    [
        ("demonstrated", True, True),
        ("demonstrated", False, False),
        ("demonstrated", None, False),  # a student's own matching, or an older consent
        ("claimed", True, False),  # "claimed" already says it
    ],
)
def test_the_context_marks_a_demonstrated_skill_only_the_candidate_describes(
    status: str, self_described: bool | None, marked: bool
) -> None:
    skill = SKILLS["python"].model_copy(update={"status": status, "self_described": self_described})
    rules = match_posting(
        [ProfileSkill(skill_id="python", status=skill.status, confidence="high")],
        REQUIREMENTS,
        parents={},
    )
    context = matching_context(
        title="T", text=TEXT, rules=rules, requirements=REQUIREMENTS,
        skills={"python": skill}, catalogue=CATALOGUE,
    )  # fmt: skip
    python, *others = context["requirements"]  # type: ignore[misc, union-attr]
    assert python.get("only_candidate_describes") == (True if marked else None)  # type: ignore[union-attr]
    assert all("only_candidate_describes" not in o for o in others)  # type: ignore[operator]


def test_the_model_is_told_the_users_language() -> None:
    _, provider = run([answer()], language="fr")
    assert "French" in provider.requests[0][0].content


# --- the checks: never raise ---------------------------------------------------------------


def test_a_skill_cant_move_up_from_the_rules_group() -> None:
    skills = [*GOOD_SKILLS[:3], verdict("swift", "matched", evidence_id="e3"),
              verdict("docker", "matched")]  # fmt: skip
    result, _ = run([answer(skills)])
    assert groups(result)["swift"] == "to_strengthen"
    assert groups(result)["docker"] == "missing"
    assert ("swift", "upgrade_not_allowed") in whys(result)
    assert ("docker", "upgrade_not_allowed") in whys(result)


def test_a_skill_can_move_down() -> None:
    skills = [verdict("python", "to_strengthen", evidence_id="e1"), verdict("java", "missing"),
              *GOOD_SKILLS[2:]]  # fmt: skip
    result, _ = run([answer(skills)])
    assert groups(result)["python"] == "to_strengthen"
    assert result["corrections"] == []


def test_an_alternative_that_moved_down_no_longer_covers() -> None:
    skills = [verdict("python", "to_strengthen", evidence_id="e1"), *GOOD_SKILLS[1:]]
    result, _ = run([answer(skills)])
    assert groups(result)["java"] == "missing"
    assert ("java", "alternative_not_matched") in whys(result)


def test_an_alternative_must_be_a_matched_requirement() -> None:
    skills = [GOOD_SKILLS[0], verdict("java", "covered_by_alternative", alternative_id="swift"),
              *GOOD_SKILLS[2:]]  # fmt: skip
    result, _ = run([answer(skills)])
    assert groups(result)["java"] == "missing"
    assert ("java", "alternative_not_matched") in whys(result)


def test_an_alternative_must_be_asked_for_in_the_same_words() -> None:
    skills = [*GOOD_SKILLS[:4], verdict("docker", "covered_by_alternative", alternative_id="git")]
    result, _ = run([answer(skills)])
    assert groups(result)["docker"] == "missing"  # "Nice to have: Docker." isn't Git's line
    assert ("docker", "alternative_not_same_line") in whys(result)


def test_a_skill_cant_be_its_own_alternative() -> None:
    skills = [GOOD_SKILLS[0], verdict("java", "covered_by_alternative", alternative_id="java"),
              *GOOD_SKILLS[2:]]  # fmt: skip
    result, _ = run([answer(skills)])
    assert groups(result)["java"] == "missing"


def test_evidence_must_be_one_of_the_requirements_pieces() -> None:
    skills = [verdict("python", "matched", evidence_id="e3"), *GOOD_SKILLS[1:]]
    result, _ = run([answer(skills)])
    python = next(s for s in result["skills"] if s["skill_id"] == "python")
    assert python["evidence_id"] == "e1"  # the strongest one
    assert ("python", "evidence_not_for_skill") in whys(result)


def test_missing_evidence_is_filled_with_the_strongest_piece() -> None:
    skills = [verdict("python", "matched"), *GOOD_SKILLS[1:]]
    result, _ = run([answer(skills)])
    assert result["skills"][0]["evidence_id"] == "e1"
    assert result["corrections"] == []


def test_a_requirement_left_out_gets_the_rules_group() -> None:
    result, _ = run([answer([s for s in GOOD_SKILLS if s["skill_id"] != "swift"])])
    assert groups(result)["swift"] == "to_strengthen"
    assert ("swift", "not_given") in whys(result)


def test_strong_needs_every_required_skill() -> None:
    result, _ = run([answer(category="strong")])  # swift is only to strengthen
    assert result["category"] == "partial"
    assert (None, "category_capped") in whys(result)


def test_strong_needs_a_posting_that_requires_something() -> None:
    only_nice = [s for s in GOOD_SKILLS if s["skill_id"] in ("python", "git")]
    reqs = PostingRequirements(
        skills=[req("python", "nice_to_have"), req("git", "nice_to_have")],
        experience=[],
        qualifications=[],
    )
    result, _ = run([answer(only_nice, category="strong")], posting=reqs)
    assert result["category"] == "partial"
    assert (None, "category_capped") in whys(result)


@pytest.mark.parametrize(
    ("level_fits", "expected"), [("yes", "strong"), ("unknown", "strong"), ("no", "partial")]
)
def test_strong_needs_a_level_that_isnt_wrong(level_fits: str, expected: str) -> None:
    without_swift = [s for s in GOOD_SKILLS if s["skill_id"] != "swift"]
    script = [answer(without_swift, category="strong", level_fits=level_fits)]
    result, _ = run(script, requirements=["python", "java", "git", "docker"])
    assert result["category"] == expected


def test_a_lower_category_is_kept() -> None:
    result, _ = run([answer(category="weak")])
    assert result["category"] == "weak"


def test_citing_an_id_it_wasnt_given_is_sent_back() -> None:
    bad = [verdict("python", "matched", evidence_id="e999"), *GOOD_SKILLS[1:]]
    result, provider = run([answer(bad), answer()])
    assert len(provider.requests) == 2
    assert "e999" in provider.requests[1][-1].content
    assert result["corrections"] == []


# --- the wording ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "You will get this internship.",
        "Your chances are good.",
        "You are the ideal candidate.",
        "The recruiter will like your project.",
        "You are an expert in Python.",
        "Don't apply to this one.",
        "Vous serez pris(e) sans problème.",
        "Vous n'avez pas le niveau.",
        "Votre maîtrise de Python est claire.",
        "Ne postulez pas.",
        "A 73 % match.",
        "Python, shown in your project (e2).",
        "Your rules_group is matched.",
    ],
)
def test_words_to_avoid_are_refused(text: str) -> None:
    assert wording_problems(text, "headline")


@pytest.mark.parametrize(
    "text",
    [
        'Python, shown in your project ("Expert Python developer, 100 % test coverage").',
        "Python, montré dans votre stage (« Expert en Python »).",
        "Matched: Python, shown in your Library API project.",
    ],
)
def test_quotes_and_plain_facts_are_allowed(text: str) -> None:
    assert wording_problems(text, "explanation") == []


def test_texts_over_the_length_limit_are_refused() -> None:
    assert wording_problems("word " * 31, "headline")
    assert wording_problems("word " * 171, "explanation")
    assert wording_problems("word " * 170, "explanation") == []


def test_a_bad_wording_is_sent_back_once_to_be_fixed() -> None:
    result, provider = run([answer(headline="You will get this internship."), answer()])
    assert len(provider.requests) == 2
    assert "you will get" in provider.requests[1][-1].content
    assert result["headline"].startswith("You have the Python")


def test_a_wording_still_bad_after_the_fix_fails_the_task() -> None:
    bad = answer(next_step="Your chances are 80 %.")
    with pytest.raises(AgentInvalidAnswerError):
        run([bad, bad])


# --- the rules' result, when the agent failed ----------------------------------------------


def test_the_rules_result_has_the_same_shape_with_codes_instead_of_sentences() -> None:
    result = rules_result(rules(), context())
    assert result["explained_by"] == "rules"
    assert result["category"] == rules().category
    assert groups(result) == {  # type: ignore[arg-type]
        "python": "matched",
        "java": "missing",
        "git": "matched",
        "swift": "to_strengthen",
        "docker": "missing",
    }
    assert result["headline"] is None
    assert result["rules_explanation"][0]["code"].startswith("summary_")  # type: ignore[index]
