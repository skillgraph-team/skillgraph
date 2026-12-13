"""Tests for the Profile Agent (M6.2). Offline: the LLM is a scripted fake behind the real
`LLMClient`, the skill list is read from its CSV files, no database.

- Every golden example (docs/design/prompts/profile_examples.json): when the model gives
  the expected answer, the agent keeps exactly those findings, and the model got the
  approved prompt, the source in a data block and the skill list.
- The checks on the answer (T-215): an unknown id is sent back by the loop; a quote that
  isn't in the source, a broad area the quote doesn't name, a typed-project type on a CV
  are rejected with a reason; a typed project's findings get type `manual_project`;
  duplicates go; a long quote is cut at a word.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from app.agents.profile import (
    PROFILE_PROMPT,
    SkillCatalogue,
    catalogue_from_taxonomy,
    check_findings,
    profile_context,
    profile_runner,
)
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from app.skills.taxonomy import read_taxonomy
from tests.llm.fakes import ScriptedProvider

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = json.loads(
    (ROOT / "docs/design/prompts/profile_examples.json").read_text(encoding="utf-8")
)["examples"]
CATALOGUE: SkillCatalogue = catalogue_from_taxonomy(read_taxonomy())


def answer(findings: list[dict[str, Any]]) -> str:
    return json.dumps({"action": "final_answer", "answer": {"findings": findings}})


def message(kind: str, text: str, language: str = "en") -> AgentMessage:
    return AgentMessage(
        sender="orchestrator",
        recipient="profile",
        task="find_skills",
        expected_schema="profile_findings_v1",
        context=profile_context(kind, text, CATALOGUE),
        language=language,  # type: ignore[arg-type]
    ).start()


def run(
    script: list[str], kind: str, text: str, language: str = "en"
) -> tuple[dict[str, JsonValue], ScriptedProvider]:
    provider = ScriptedProvider(script)
    result = profile_runner(LLMClient(provider), CATALOGUE)(message(kind, text, language))
    return result, provider


def finding(skill_id: str, evidence_type: str, quote: str, section: str | None) -> dict[str, Any]:
    return {
        "skill_id": skill_id,
        "evidence_type": evidence_type,
        "quote": quote,
        "section": section,
    }


# --- the golden examples ---------------------------------------------------------------


@pytest.mark.parametrize("example", EXAMPLES, ids=[e["id"] for e in EXAMPLES])
def test_the_expected_answer_of_each_golden_example_is_kept_as_is(example: dict[str, Any]) -> None:
    expected = example["expected"]["findings"]
    result, provider = run(
        [answer(expected)],
        example["source"]["kind"],
        example["source"]["text"],
        example["answer_language"],
    )

    assert result["findings"] == expected
    assert result["rejected"] == []
    system, user = provider.requests[0][0].content, provider.requests[0][1].content
    assert system.startswith(PROFILE_PROMPT)  # the approved prompt, as is
    assert "Task: find_skills" in user
    assert json.dumps(example["source"]["text"], ensure_ascii=False)[1:20] in user
    assert '"python: Python"' in user  # the skill list is in the context


def test_the_prompt_is_the_approved_file() -> None:
    path = ROOT / "docs/design/prompts/profile_agent.prompt.txt"
    assert path.read_text(encoding="utf-8") == PROFILE_PROMPT


def test_the_context_has_the_source_and_one_line_per_skill() -> None:
    context = profile_context("cv", "Skills\nPython", CATALOGUE)
    assert context["source"] == {"kind": "cv", "text": "Skills\nPython"}
    skill_list = context["skill_list"]
    assert isinstance(skill_list, list)
    assert len(skill_list) == len(CATALOGUE.skills)
    assert "rest-api: REST APIs" in skill_list


# --- the checks on the answer ----------------------------------------------------------

P1 = next(e for e in EXAMPLES if e["id"] == "p1_en_list_and_project")
P5 = next(e for e in EXAMPLES if e["id"] == "p5_en_manual_project_off_list_skill")


def test_an_id_off_the_skill_list_is_sent_back_and_the_corrected_answer_kept() -> None:
    text = P5["source"]["text"]
    quote = "A small web app written in Elm, with a Flask backend and an SQLite database."
    result, provider = run(
        [
            answer([finding("elm", "manual_project", quote, None)]),
            answer([finding("flask", "manual_project", quote, None)]),
        ],
        "manual_project",
        text,
    )
    assert [f["skill_id"] for f in result["findings"]] == ["flask"]  # type: ignore[index]
    assert "skill:elm" in provider.requests[1][-1].content


def test_a_quote_that_isnt_in_the_source_is_rejected() -> None:
    made_up = finding("docker", "cv_skills_list", "Python, Git, Docker", "Skills")
    result, _ = run([answer([*P1["expected"]["findings"], made_up])], "cv", P1["source"]["text"])
    assert result["findings"] == P1["expected"]["findings"]
    assert result["rejected"] == [{"finding": made_up, "reason": "quote_not_in_source"}]


def test_a_broad_area_is_kept_only_when_the_quote_names_it() -> None:
    """ "Named" = the area's name or one of its aliases (the list System A matches), so
    the check stops areas guessed from tools; the prompt's rule 8 is stricter."""
    quote = "A small web app written in Elm, with a Flask backend and an SQLite database."
    full_stack = finding("full-stack-development", "manual_project", quote, None)
    web = finding("web-development", "manual_project", quote, None)  # "a web app" isn't it
    result, _ = run([answer([full_stack, web])], "manual_project", P5["source"]["text"])
    assert result["findings"] == []
    assert result["rejected"] == [
        {"finding": full_stack, "reason": "area_not_named"},
        {"finding": web, "reason": "area_not_named"},
    ]

    text = "Experience\nBackend developer intern at Atlas: payment services."
    named = finding(
        "backend-development",
        "cv_experience",
        "Backend developer intern at Atlas: payment services.",
        "Experience",
    )
    result, _ = run([answer([named])], "cv", text)
    assert result["findings"] == [named]

    french = "Expérience\nStage en développement web chez Numédia."
    named_fr = finding(
        "web-development", "cv_experience", "Stage en développement web chez Numédia.", "Expérience"
    )
    result, _ = run([answer([named_fr])], "cv", french, "fr")
    assert result["findings"] == [named_fr]


def test_a_typed_projects_findings_get_type_manual_project() -> None:
    quote = "I wrote the HTML and CSS by hand."
    result, _ = run(
        [answer([finding("html", "cv_project", quote, None)])],
        "manual_project",
        P5["source"]["text"],
    )
    assert result["findings"] == [finding("html", "manual_project", quote, None)]


P9 = next(e for e in EXAMPLES if e["id"] == "p9_fr_portfolio_site")


def test_a_portfolios_findings_get_type_portfolio_project() -> None:
    """M12.9 (D-043): whatever type the model gives, a portfolio finding is a portfolio's."""
    quote = "Déployée avec Docker sur un petit serveur."
    result, _ = run(
        [answer([finding("docker", "cv_project", quote, "Carte des pistes cyclables")])],
        "portfolio",
        P9["source"]["text"],
        "fr",
    )
    assert result["findings"] == [
        finding("docker", "portfolio_project", quote, "Carte des pistes cyclables")
    ]


def test_a_cv_finding_cant_be_a_portfolio_project() -> None:
    wrong = finding("python", "portfolio_project", "Python, Git", "Skills")
    result, _ = run([answer([wrong])], "cv", P1["source"]["text"])
    assert result["rejected"] == [{"finding": wrong, "reason": "wrong_evidence_type"}]


def test_a_cv_finding_cant_be_a_typed_project() -> None:
    wrong = finding("python", "manual_project", "Python, Git", "Skills")
    result, _ = run([answer([wrong])], "cv", P1["source"]["text"])
    assert result["findings"] == []
    assert result["rejected"] == [{"finding": wrong, "reason": "wrong_evidence_type"}]


def test_duplicates_are_dropped() -> None:
    once = finding("python", "cv_skills_list", "Python, Git", "Skills")
    result, _ = run([answer([once, once])], "cv", P1["source"]["text"])
    assert result["findings"] == [once]
    assert result["rejected"] == []


def test_a_long_quote_is_cut_at_a_word_and_marked() -> None:
    sentence = "Built " + "a very large data pipeline with Python " * 10 + "for the finance team."
    text = f"Projects\n{sentence}"
    result, _ = run([answer([finding("python", "cv_project", sentence, "Projects")])], "cv", text)
    kept = result["findings"][0]  # type: ignore[index]
    assert len(kept["quote"]) <= 300
    assert kept["quote"].endswith("…")
    assert sentence.startswith(kept["quote"].removesuffix("…"))
    assert not kept["quote"].removesuffix("…").endswith(" ")


def test_a_quote_the_model_already_cut_with_an_ellipsis_is_accepted() -> None:
    quote = "Library app: built a REST API with FastAPI…"
    result, _ = run(
        [answer([finding("fastapi", "cv_project", quote, "Projects")])], "cv", P1["source"]["text"]
    )
    assert result["findings"] == [finding("fastapi", "cv_project", quote, "Projects")]


def test_check_findings_works_without_the_llm() -> None:
    kept, rejected = check_findings([], kind="cv", text="", catalogue=CATALOGUE)
    assert (kept, rejected) == ([], [])
