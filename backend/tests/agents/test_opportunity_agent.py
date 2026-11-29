"""Tests for the Opportunity Agent (M7.2). Offline: the LLM is a scripted fake behind the
real `LLMClient`, the skill list is read from its CSV files, no database. Postings are in
English and French (D-030: no Arabic postings), one language per run.

- When the model gives a correct answer for an English and a French posting, the agent
  keeps it as is; the model got the prompt file, the posting in a data block, the skill
  list and the posting's language.
- The checks on the answer: an id off the list is sent back by the loop; a raw_text that
  isn't in the posting and a broad area the text doesn't name are rejected with a
  reason; a skill listed twice keeps the higher importance; a long raw_text is cut.
"""

import json
from pathlib import Path
from typing import Any

from pydantic import JsonValue

from app.agents.opportunity import (
    OPPORTUNITY_PROMPT,
    check_requirements,
    opportunity_context,
    opportunity_runner,
)
from app.agents.profile import SkillCatalogue, catalogue_from_taxonomy
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from app.opportunities.requirements import PostingRequirements
from app.skills.taxonomy import read_taxonomy
from tests.llm.fakes import ScriptedProvider

ROOT = Path(__file__).resolve().parents[3]
CATALOGUE: SkillCatalogue = catalogue_from_taxonomy(read_taxonomy())

ENGLISH = """Junior developer, 0 to 2 years of experience.

You will
- Build REST endpoints with FastAPI.

Required
- Student in computer science.
- Python and SQL.

Nice to have: Docker.
"""
FRENCH = """Stage de 6 mois.

Missions
- Développer des écrans en React.

Profil
- Étudiant(e) en master informatique.
- JavaScript et TypeScript.

Un plus : Docker.
"""


def skill(skill_id: str, importance: str, raw_text: str) -> dict[str, Any]:
    return {"importance": importance, "raw_text": raw_text, "skill_id": skill_id}


def answer(
    skills: list[dict[str, Any]],
    experience: list[dict[str, Any]] | None = None,
    qualifications: list[dict[str, Any]] | None = None,
) -> str:
    body = {
        "skills": skills,
        "experience": experience or [],
        "qualifications": qualifications or [],
    }
    return json.dumps({"action": "final_answer", "answer": body})


def run(
    script: list[str], text: str, language: str = "en"
) -> tuple[dict[str, JsonValue], ScriptedProvider]:
    provider = ScriptedProvider(script)
    message = AgentMessage(
        sender="orchestrator",
        recipient="opportunity",
        task="extract_requirements",
        expected_schema="posting_requirements_v1",
        context=opportunity_context(text, CATALOGUE),
        language=language,  # type: ignore[arg-type]
    ).start()
    return opportunity_runner(LLMClient(provider), CATALOGUE)(message), provider


ENGLISH_ANSWER = {
    "skills": [
        skill("python", "required", "Python and SQL."),
        skill("sql", "required", "Python and SQL."),
        skill("rest-api", "nice_to_have", "Build REST endpoints with FastAPI."),
        skill("fastapi", "nice_to_have", "Build REST endpoints with FastAPI."),
        skill("docker", "nice_to_have", "Nice to have: Docker."),
    ],
    "experience": [
        {
            "importance": "required",
            "raw_text": "Junior developer, 0 to 2 years of experience.",
            "min_years": 0.0,
        }
    ],
    "qualifications": [{"importance": "required", "raw_text": "Student in computer science."}],
}
FRENCH_ANSWER = {
    "skills": [
        skill("javascript", "required", "JavaScript et TypeScript."),
        skill("typescript", "required", "JavaScript et TypeScript."),
        skill("react", "nice_to_have", "Développer des écrans en React."),
        skill("docker", "nice_to_have", "Un plus : Docker."),
    ],
    "experience": [],
    "qualifications": [
        {"importance": "required", "raw_text": "Étudiant(e) en master informatique."}
    ],
}


def test_a_correct_english_answer_is_kept_as_is() -> None:
    result, provider = run([answer(**ENGLISH_ANSWER)], ENGLISH)
    assert result["requirements"] == ENGLISH_ANSWER
    assert result["rejected"] == []
    system, user = provider.requests[0][0].content, provider.requests[0][1].content
    assert system.startswith(OPPORTUNITY_PROMPT)  # the prompt file, as is
    assert "Task: extract_requirements" in user
    assert '<data from="context">' in user  # the posting is data, not orders (M5.2)
    assert json.dumps(ENGLISH, ensure_ascii=False)[1:30] in user
    assert '"python: Python"' in user  # the skill list is in the context


def test_a_correct_french_answer_is_kept_and_the_run_is_in_french() -> None:
    result, provider = run([answer(**FRENCH_ANSWER)], FRENCH, language="fr")
    assert result["requirements"] == FRENCH_ANSWER
    system = provider.requests[0][0].content
    assert "Write every text meant for people in French" in system


def test_the_prompt_is_the_file() -> None:
    path = ROOT / "docs/design/prompts/opportunity_agent.prompt.txt"
    assert path.read_text(encoding="utf-8") == OPPORTUNITY_PROMPT


def test_an_id_off_the_skill_list_is_sent_back_and_the_corrected_answer_kept() -> None:
    result, provider = run(
        [
            answer([skill("sqlite3000", "required", "Python and SQL.")]),
            answer([skill("sql", "required", "Python and SQL.")]),
        ],
        ENGLISH,
    )
    requirements = PostingRequirements.model_validate(result["requirements"])
    assert [s.skill_id for s in requirements.skills] == ["sql"]
    assert "skill:sqlite3000" in provider.requests[1][-1].content


def check(answer_body: dict[str, Any], text: str = ENGLISH) -> tuple[dict[str, Any], list[Any]]:
    kept, rejected = check_requirements(
        PostingRequirements.model_validate(answer_body), text=text, catalogue=CATALOGUE
    )
    return kept.model_dump(mode="json"), [r.model_dump(mode="json") for r in rejected]


def test_text_that_isnt_in_the_posting_is_rejected() -> None:
    made_up = skill("kubernetes", "required", "Kubernetes in production.")
    experience = {"importance": "required", "raw_text": "Three years of Java.", "min_years": 3}
    kept, rejected = check({"skills": [made_up], "experience": [experience], "qualifications": []})
    assert kept == {"skills": [], "experience": [], "qualifications": []}
    assert [r["reason"] for r in rejected] == ["quote_not_in_source", "quote_not_in_source"]


def test_a_broad_area_is_kept_only_when_the_text_names_it() -> None:
    guessed = skill("backend-development", "nice_to_have", "Build REST endpoints with FastAPI.")
    text = "Required\n- Backend development in Python.\n"
    named = skill("backend-development", "required", "Backend development in Python.")
    kept, rejected = check({"skills": [guessed], "experience": [], "qualifications": []})
    assert kept["skills"] == [] and rejected[0]["reason"] == "area_not_named"
    kept, rejected = check({"skills": [named], "experience": [], "qualifications": []}, text)
    assert kept["skills"] == [named] and rejected == []


def test_a_skill_listed_twice_keeps_the_higher_importance() -> None:
    twice = [
        skill("docker", "nice_to_have", "Nice to have: Docker."),
        skill("docker", "required", "Python and SQL."),  # wrong text for docker, but in source
    ]
    kept, _ = check({"skills": twice, "experience": [], "qualifications": []})
    assert kept["skills"] == [twice[1]]


def test_a_long_raw_text_is_cut_at_a_word() -> None:
    line = "Python " + "and more Python " * 30
    text = f"Required\n- {line.strip()}\n"
    kept, _ = check(
        {"skills": [skill("python", "required", line.strip())], "experience": [],
         "qualifications": []},
        text,
    )  # fmt: skip
    cut = kept["skills"][0]["raw_text"]
    assert len(cut) <= 300 and cut.endswith("…") and cut.removesuffix("…") in text


def test_a_raw_text_the_model_already_cut_is_accepted() -> None:
    kept, rejected = check(
        {"skills": [skill("python", "required", "Python and…")], "experience": [],
         "qualifications": []}
    )  # fmt: skip
    assert rejected == [] and kept["skills"][0]["raw_text"] == "Python and…"
