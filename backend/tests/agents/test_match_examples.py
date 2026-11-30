"""The 5 worked examples of docs/design/match-explanations.md §6 as tests (M7.5).

Each example is a labeled pair run on the real test profile and posting, with the same
inputs as the evaluation (eval/match.py: the rules' profile with its evidence, the rules'
reading of the posting). The LLM is scripted with the guideline's ideal answer (its
groups and wording); where a model is likely to go wrong (calling a Swift hint a match,
calling a graduate "strong" for a second-year internship), the script makes that mistake
and the test checks that the checks fix it. Offline, no database.

What each test checks is the example's "Must contain": the category, the group of each
named skill, the evidence it cites, the level, and that the text is in the profile's
language and passes the wording rules. Not the exact words.
"""

import json
from dataclasses import dataclass
from functools import cache
from typing import Any

import pytest
from pydantic import JsonValue

from app.agents.matching import background_of, matching_context, matching_runner
from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from app.skills.index import SkillIndex
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import ProfileSkill, match_posting, parents_of
from app.skills.taxonomy import read_taxonomy
from eval.match import match_skills
from eval.opportunities import load_postings
from eval.profiles import load_profiles
from tests.llm.fakes import ScriptedProvider

WORK_TYPES = {"cv_experience", "cv_project", "manual_project", "repo_code"}


@cache
def _data() -> tuple[Any, ...]:
    taxonomy = read_taxonomy()
    return (
        SkillIndex.from_csv(),
        parents_of((r.child_id, r.parent_id) for r in taxonomy.relations),
        catalogue_from_taxonomy(taxonomy),
        {p.id: p for p in load_profiles()},
        {p.id: p for p in load_postings()},
    )


@dataclass
class Example:
    profile_id: str
    posting_id: str
    category: str  # what the scripted model says
    level_fits: str
    groups: dict[str, str]  # changes to the rules' groups the model makes
    alternatives: dict[str, str]
    headline: str
    explanation: str
    next_step: str


def context_for(profile_id: str, posting_id: str) -> tuple[dict[str, JsonValue], str]:
    index, parents, catalogue, profiles, postings = _data()
    profile, posting = profiles[profile_id], postings[posting_id]
    skills = match_skills(profile, index)
    requirements = find_requirements(posting.description, index)
    rules = match_posting(
        [ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
         for s in skills],
        requirements,
        parents=parents,
    )  # fmt: skip
    context = matching_context(
        title=posting.title,
        text=posting.description,
        rules=rules,
        requirements=requirements,
        skills={s.skill_id: s for s in skills},
        catalogue=catalogue,
        background=background_of(skills),
    )
    return context, profile.language


def run_example(ex: Example) -> tuple[dict[str, Any], dict[str, Any], str]:
    """The checked result, the context's requirements by id, and the language."""
    context, language = context_for(ex.profile_id, ex.posting_id)
    requirements = {r["skill_id"]: r for r in context["requirements"]}  # type: ignore[union-attr,index]
    skills = []
    for skill_id, r in requirements.items():
        group = ex.groups.get(skill_id, r["rules_group"])
        item: dict[str, Any] = {"skill_id": skill_id, "group": group}
        if skill_id in ex.alternatives:
            item["alternative_id"] = ex.alternatives[skill_id]
        skills.append(item)
    body = {
        "skills": skills,
        "category": ex.category,
        "level_fits": ex.level_fits,
        "headline": ex.headline,
        "explanation": ex.explanation,
        "next_step": ex.next_step,
    }
    provider = ScriptedProvider([json.dumps({"action": "final_answer", "answer": body})])
    message = AgentMessage(
        sender="orchestrator",
        recipient="matching",
        task="explain_match",
        expected_schema="match_explanation_v1",
        context=context,
        language=language,  # type: ignore[arg-type]
    ).start()
    result = matching_runner(LLMClient(provider))(message)
    assert len(provider.requests) == 1  # the wording passed the first time
    return result, requirements, language


def group_of(result: dict[str, Any], skill_id: str) -> str:
    return next(s["group"] for s in result["skills"] if s["skill_id"] == skill_id)


def cited(result: dict[str, Any], requirements: dict[str, Any], skill_id: str) -> dict[str, Any]:
    """The piece of evidence the result cites for `skill_id`."""
    evidence_id = next(s["evidence_id"] for s in result["skills"] if s["skill_id"] == skill_id)
    return next(e for e in requirements[skill_id]["evidence"] if e["evidence_id"] == evidence_id)


FRENCH_WORDS = {"vous", "votre", "vos", "le", "la", "les", "des", "du", "est", "une", "avec"}
ENGLISH_WORDS = {"you", "your", "the", "and", "is", "with", "this", "for", "in"}


def language_of(text: str) -> str:
    words = text.lower().replace("'", " ").split()
    fr = sum(w in FRENCH_WORDS for w in words)
    en = sum(w in ENGLISH_WORDS for w in words)
    return "fr" if fr > en else "en"


def assert_in_language(result: dict[str, Any], language: str) -> None:
    for field in ("headline", "explanation", "next_step"):
        assert language_of(result[field]) == language, field


# --- Example 1 · Strong · p01 × o01 (English) ----------------------------------------------

EXAMPLE_1 = Example(
    "p01", "o01", "strong", "yes", groups={}, alternatives={},
    headline="Your Library API project is the kind of work this internship asks for.",
    explanation=(
        "Matched: Python, shown in your projects and your library-api repository. SQL and "
        "relational databases, shown through PostgreSQL in your Library API project. Git, "
        "listed in your skills. Level: the posting is for third-year or master's students; "
        "your CV says third year. Nice to have: Docker is listed in your skills; AWS isn't "
        "in your profile."
    ),
    next_step="Mention the API project and its tests first in your application.",
)  # fmt: skip


def test_example_1_strong() -> None:
    result, reqs, language = run_example(EXAMPLE_1)
    assert result["category"] == "strong"
    for skill_id in ("python", "sql", "databases", "git", "api-design"):
        assert group_of(result, skill_id) == "matched", skill_id
    assert cited(result, reqs, "python")["type"] in WORK_TYPES  # demonstrated, not a list
    assert next(s for s in result["skills"] if s["skill_id"] == "sql")["via"] == "postgresql"
    assert "PostgreSQL" in cited(result, reqs, "sql")["quote"]
    assert cited(result, reqs, "git")["type"] == "cv_skills_list"  # claimed: "listed"
    assert group_of(result, "docker") == "matched" and group_of(result, "aws") == "missing"
    assert result["level_fits"] == "yes"
    assert result["corrections"] == []
    assert_in_language(result, language)


# --- Example 2 · Strong, with an "or" requirement · p12 × o19 (French) ---------------------

EXAMPLE_2 = Example(
    "p12", "o19", "strong", "yes",
    groups={"symfony": "covered_by_alternative"}, alternatives={"symfony": "laravel"},
    headline=(
        "Votre stage en agence couvre ce que l'offre demande, avec Laravel au lieu de "
        "Symfony, que l'offre accepte."
    ),
    explanation=(
        "Présentes : PHP et Laravel, démontrés par votre stage (« Développement d'un module "
        "de réservation en PHP avec le framework Laravel. ») et votre dépôt petites-annonces. "
        "MySQL, mentionné dans votre stage. Git, mentionné dans vos compétences. Niveau : "
        "l'offre vise une licence professionnelle, un BUT ou un master ; vous êtes en licence "
        "professionnelle. À savoir : l'équipe travaille avec Symfony et demande d'être prêt(e) "
        "à passer de Laravel à Symfony."
    ),
    next_step="Un petit projet Symfony montrerait que vous pouvez faire ce passage.",
)  # fmt: skip


def test_example_2_strong_with_an_or_requirement() -> None:
    result, reqs, language = run_example(EXAMPLE_2)
    assert result["category"] == "strong"
    symfony = next(s for s in result["skills"] if s["skill_id"] == "symfony")
    assert symfony["group"] == "covered_by_alternative"  # not listed as missing
    assert symfony["alternative_id"] == "laravel"
    for skill_id in ("php", "laravel", "mysql", "git"):
        assert group_of(result, skill_id) == "matched", skill_id
    assert cited(result, reqs, "php")["type"] == "cv_experience"  # the internship
    assert cited(result, reqs, "laravel")["type"] in WORK_TYPES
    assert result["corrections"] == []
    assert_in_language(result, language)


# --- Example 3 · Borderline: the skills fit, the level doesn't · p05 × o33 (English) -------

EXAMPLE_3 = Example(
    "p05", "o33", "strong", "no",  # the model calls it strong anyway: capped
    groups={"python": "covered_by_alternative"}, alternatives={"python": "java"},
    headline=(
        "You have more than the Java basics this internship asks for, but it is meant for "
        "second-year students."
    ),
    explanation=(
        'Matched: Java, shown in your year as a junior developer ("Developed REST endpoints in '
        'Java with Spring Boot for the shipment tracking service."). Level: the posting is for '
        '"Second-year student in computer science."; your CV shows a degree (2025) and a year '
        "of work."
    ),
    next_step=(
        "Junior developer postings fit your experience better; this one is aimed at students "
        "starting out."
    ),
)  # fmt: skip


def test_example_3_borderline_on_level_is_never_strong() -> None:
    result, reqs, language = run_example(EXAMPLE_3)
    assert result["category"] == "partial"
    assert (None, "category_capped") in [(c["skill_id"], c["why"]) for c in result["corrections"]]
    assert group_of(result, "java") == "matched"
    assert cited(result, reqs, "java")["type"] == "cv_experience"
    assert group_of(result, "python") == "covered_by_alternative"  # "Java or Python"
    assert result["level_fits"] == "no"
    assert_in_language(result, language)


# --- Example 4 · Poor match · p17 × o31 (French) -------------------------------------------

EXAMPLE_4 = Example(
    "p17", "o31", "weak", "yes", groups={}, alternatives={},
    headline="L'offre est centrée sur Python, que votre profil ne montre pas.",
    explanation=(
        "Manquantes : Python et un framework web Python ; l'offre demande « Python, avec un "
        "projet d'API web (Django, Flask ou FastAPI) ». Présentes : SQL et Git, mentionnés "
        "dans vos compétences. À savoir : votre stage montre des services REST en Java "
        "(« Développement de services REST avec Spring Boot et Spring Data JPA. ») : c'est le "
        "même type de travail, dans un autre langage."
    ),
    next_step=(
        "Une petite API en Python avec FastAPI ou Django rendrait ce type d'offre accessible."
    ),
)  # fmt: skip


def test_example_4_poor_match() -> None:
    result, reqs, language = run_example(EXAMPLE_4)
    assert result["category"] == "weak"
    for skill_id in ("python", "django", "flask", "fastapi"):
        assert group_of(result, skill_id) == "missing", skill_id
        assert "Python, avec un projet d'API web" in reqs[skill_id]["raw_text"]  # quotable
    for skill_id in ("sql", "git"):
        assert group_of(result, skill_id) == "matched"
        assert cited(result, reqs, skill_id)["type"] == "cv_skills_list"  # "mentionnés"
    assert result["corrections"] == []
    assert "pas le niveau" not in result["explanation"]
    assert_in_language(result, language)


# --- Example 5 · Near-miss: same platform, different stack · p08 × o11 (English) -----------

EXAMPLE_5 = Example(
    "p08", "o11", "weak", "yes",
    groups={"swift": "matched"},  # the model takes the Swift hint for Swift work: lowered
    alternatives={},
    headline="This internship needs Swift and SwiftUI; your mobile work is in Flutter.",
    explanation=(
        'Missing: SwiftUI. The posting asks for "Swift and SwiftUI, with at least one iOS app '
        'you built". To strengthen: Swift, only a hint: campus-events has 400 bytes of Swift '
        "next to 61 KB of Dart, about the size of the file Flutter generates for iOS. Matched: "
        'Git, listed in your skills. Worth knowing: your Campus events app shows cross-platform '
        'mobile work ("Built a cross-platform app in Flutter (Dart)…").'
    ),
    next_step=(
        "A small SwiftUI screen in a repository of your own would be the first evidence of "
        "Swift."
    ),
)  # fmt: skip


def test_example_5_a_small_trace_is_never_a_match() -> None:
    result, reqs, language = run_example(EXAMPLE_5)
    assert result["category"] == "weak"
    assert group_of(result, "swift") == "to_strengthen"
    assert ("swift", "upgrade_not_allowed") in [
        (c["skill_id"], c["why"]) for c in result["corrections"]
    ]
    assert cited(result, reqs, "swift")["type"] == "repo_language"
    assert reqs["swift"]["status"] == "unverified"  # "only a hint"
    assert group_of(result, "swiftui") == "missing"
    assert group_of(result, "git") == "matched"
    assert_in_language(result, language)


@pytest.mark.parametrize(
    "ex", [EXAMPLE_1, EXAMPLE_2, EXAMPLE_3, EXAMPLE_4, EXAMPLE_5], ids=lambda e: e.profile_id
)
def test_each_example_is_in_its_profiles_language(ex: Example) -> None:
    _, _, language = run_example(ex)
    assert language == ("fr" if ex.profile_id in ("p12", "p17") else "en")
