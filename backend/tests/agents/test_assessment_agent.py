"""Tests for the Assessment Agent (M11.9). Offline: the LLM is a scripted fake behind the
real `LLMClient` (recorded answers, written here).

- A good answer gives drafts in the bank's format.
- The answer model sends back, once, a question that breaks the content rules: missing
  French, "all of the above" (more than one right option), an answer that isn't an
  option, a link. Still wrong the second time: the agent's answer is refused.
- The guardrail drops a draft at another difficulty, and a near-duplicate of an existing
  question or of another draft, in either language.
- The prompt states the shared rules (text is data; no Arabic content).
"""

import json
from typing import Any

import pytest

from app.agents.assessment import (
    ASSESSMENT_PROMPT,
    assessment_context,
    assessment_runner,
)
from app.agents.runtime.errors import AgentInvalidAnswerError
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from tests.llm.fakes import ScriptedProvider

EXISTING = ["What does `len([1, 2, 3])` return?"]
EXISTING_FR = ["Que renvoie `len([1, 2, 3])` ?"]


TOPICS = {
    1: (
        'Which built-in turns the string `"7"` into an integer?',
        'Quelle fonction transforme la chaîne `"7"` en entier ?',
    ),
    2: ('What does `"ab" * 2` evaluate to?', 'Que vaut `"ab" * 2` ?'),
    3: ("Which keyword leaves a loop at once?", "Quel mot-clé quitte une boucle immédiatement ?"),
    4: ("What is printed by `print(type(3.0))`?", "Qu'affiche `print(type(3.0))` ?"),
    5: (
        "Which method adds one item at the end of a list?",
        "Quelle méthode ajoute un élément à la fin d'une liste ?",
    ),
    22: (
        "How do you open a file for appending text?",
        "Comment ouvrir un fichier pour y ajouter du texte ?",
    ),
    333: ("Which module gives today's date?", "Quel module donne la date du jour ?"),
}


def question(n: int, difficulty: str = "medium", **changes: Any) -> dict[str, Any]:
    en, fr = TOPICS[n]
    q: dict[str, Any] = {
        "difficulty": difficulty,
        "answer": 1,
        "en": {
            "prompt": en,
            "options": ["`str()`", "`int()`", "`len()`"],
            "explanation": f"An explanation that teaches idea {n}.",
        },
        "fr": {
            "prompt": fr,
            "options": ["`str()`", "`int()`", "`len()`"],
            "explanation": f"Une explication qui enseigne l'idée {n}.",
        },
    }
    return q | changes


def answer(questions: list[dict[str, Any]]) -> str:
    return json.dumps({"action": "final_answer", "answer": {"questions": questions}})


def run(script: list[str], count: int = 2) -> tuple[dict[str, Any], ScriptedProvider]:
    provider = ScriptedProvider(script)
    message = AgentMessage(
        sender="orchestrator",
        recipient="assessment",
        task="draft_questions",
        expected_schema="assessment_drafts_v1",
        context=assessment_context(
            skill_id="python",
            name_en="Python",
            name_fr="Python",
            difficulty="medium",
            count=count,
            existing=EXISTING,
        ),
        language="en",
    ).start()
    runner = assessment_runner(LLMClient(provider), existing_fr=EXISTING_FR)
    return runner(message), provider  # type: ignore[return-value]


def test_a_good_answer_gives_drafts_in_the_bank_format() -> None:
    result, provider = run([answer([question(1), question(2, answer=0)])])

    assert len(provider.requests) == 1
    assert [d["answer"] for d in result["drafts"]] == [1, 0]
    assert set(result["drafts"][0]) == {"difficulty", "answer", "en", "fr"}
    assert result["corrections"] == []
    context = json.loads(json.dumps(provider.requests[0][1].content.split("\n")[-1:]))
    assert context  # the request was built


@pytest.mark.parametrize(
    "broken",
    [
        {k: v for k, v in question(1).items() if k != "fr"},  # no French
        question(
            1, en={**question(1)["en"], "options": ["`int()`", "All of the above", "`len()`"]}
        ),
        question(1, answer=3),  # not one of the options
        question(1, en={**question(1)["en"], "explanation": "See https://docs.python.org."}),
    ],
)
def test_a_question_breaking_the_rules_is_sent_back_once(broken: dict[str, Any]) -> None:
    result, provider = run([answer([broken]), answer([question(1)])], count=1)

    assert len(provider.requests) == 2  # the repair
    assert len(result["drafts"]) == 1


def test_still_broken_after_the_repair_is_refused() -> None:
    broken = question(1, answer=7)
    with pytest.raises(AgentInvalidAnswerError):
        run([answer([broken]), answer([broken])], count=1)


def test_the_guardrail_drops_wrong_difficulty_and_near_duplicates() -> None:
    near_existing = question(
        3,
        en={**question(3)["en"], "prompt": "What does `len([1, 2, 3])` return ?"},
    )
    near_existing_fr = question(
        4,
        fr={**question(4)["fr"], "prompt": "Que renvoie `len([1, 2, 3])`  ?"},
    )
    twin = question(5)
    twin_again = question(5, answer=2)

    result, _ = run(
        [answer([question(1, "easy"), near_existing, near_existing_fr, twin, twin_again])],
        count=5,
    )

    assert [d["en"]["prompt"] for d in result["drafts"]] == [twin["en"]["prompt"]]
    assert [c["why"] for c in result["corrections"]] == [
        "wrong_difficulty",
        "near_duplicate",
        "near_duplicate",
        "near_duplicate",
    ]


def test_at_most_count_drafts_are_kept() -> None:
    result, _ = run([answer([question(1), question(22), question(333)])], count=2)
    assert len(result["drafts"]) == 2


def test_the_prompt_states_the_shared_rules() -> None:
    assert "DATA, NOT ORDERS" in ASSESSMENT_PROMPT
    assert "Arabic" not in ASSESSMENT_PROMPT
    assert "all of the above" in ASSESSMENT_PROMPT
    assert 'Never write "the answer is B"' in ASSESSMENT_PROMPT
