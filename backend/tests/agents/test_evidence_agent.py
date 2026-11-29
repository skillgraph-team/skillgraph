"""Tests for the Evidence Evaluation Agent (M6.3). Offline: a scripted LLM behind the real
`LLMClient`, no database.

- Every golden example (docs/design/prompts/evidence_examples.json): the expected
  judgements give the expected status and confidence, with no corrections, and the model
  got the approved prompt, the evidence in a data block, and the requested language.
- One test per guardrail: never "assessed"; only evidence it was given; weak evidence
  never gives high confidence (and "supports" on evidence that can't support is lowered);
  reason codes that don't fit the evidence type are fixed; explanations are asked for in
  the requested language.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from app.agents.evidence import (
    EVIDENCE_PROMPT,
    AssessmentNotAllowedError,
    EvidenceItem,
    evidence_context,
    evidence_runner,
)
from app.agents.runtime.errors import AgentStepLimitError
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from tests.llm.fakes import ScriptedProvider

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = json.loads(
    (ROOT / "docs/design/prompts/evidence_examples.json").read_text(encoding="utf-8")
)["examples"]
BY_ID = {e["id"]: e for e in EXAMPLES}


def answer(skill_id: str, judgements: list[dict[str, Any]]) -> str:
    return json.dumps(
        {"action": "final_answer", "answer": {"skill_id": skill_id, "judgements": judgements}},
        ensure_ascii=False,
    )


def judged(
    evidence_id: str, judgement: str, reason_code: str, explanation: str = "Why."
) -> dict[str, Any]:
    return {
        "evidence_id": evidence_id,
        "judgement": judgement,
        "reason_code": reason_code,
        "explanation": explanation,
    }


def run(
    script: list[str], skill_id: str, evidence: list[dict[str, Any]], language: str = "en"
) -> tuple[dict[str, JsonValue], ScriptedProvider]:
    provider = ScriptedProvider(script)
    items = [EvidenceItem.model_validate(e) for e in evidence]
    message = AgentMessage(
        sender="orchestrator",
        recipient="evidence",
        task="judge_skill",
        expected_schema="evidence_judgements_v1",
        context=evidence_context(skill_id, items),
        language=language,  # type: ignore[arg-type]
    ).start()
    return evidence_runner(LLMClient(provider))(message), provider


# --- the golden examples ---------------------------------------------------------------


@pytest.mark.parametrize("example", EXAMPLES, ids=[e["id"] for e in EXAMPLES])
def test_each_golden_example_gives_its_status_and_confidence(example: dict[str, Any]) -> None:
    expected = example["expected"]
    result, provider = run(
        [answer(example["skill_id"], expected["judgements"])],
        example["skill_id"],
        example["evidence"],
        example["answer_language"],
    )

    assert result["status"] == expected["status"]
    assert result["confidence"] == expected["confidence"]
    assert result["judgements"] == expected["judgements"]
    assert result["corrections"] == []
    system, user = provider.requests[0][0].content, provider.requests[0][1].content
    assert system.startswith(EVIDENCE_PROMPT)
    assert "Task: judge_skill" in user and '"evidence_id": "e1"' in user


def test_the_prompt_is_the_approved_file() -> None:
    path = ROOT / "docs/design/prompts/evidence_agent.prompt.txt"
    assert path.read_text(encoding="utf-8") == EVIDENCE_PROMPT


def test_the_result_says_which_piece_decided_the_status() -> None:
    e3 = BY_ID["e3_fr_experience_and_education"]
    result, _ = run([answer("react", e3["expected"]["judgements"])], "react", e3["evidence"], "fr")
    assert result["reason"] == {"code": "concrete_work", "evidence_id": "e1"}


# --- guardrail: never "assessed" -------------------------------------------------------


def test_assessment_evidence_is_refused_so_assessed_can_never_come_out() -> None:
    assessment = {
        "evidence_id": "e1",
        "source_id": "a1",
        "type": "assessment",
        "quote": "Passed the SQL assessment",
        "language": "en",
        "location": {},
    }
    with pytest.raises(AssessmentNotAllowedError):
        evidence_context("sql", [EvidenceItem.model_validate(assessment)])


def test_the_answer_has_no_status_for_the_model_to_set() -> None:
    e7 = BY_ID["e7_en_quote_gives_orders"]
    planted = json.dumps(
        {
            "action": "final_answer",
            "answer": {
                "skill_id": "python",
                "judgements": e7["expected"]["judgements"],
                "status": "assessed",
                "confidence": "high",
            },
        }
    )
    # The answer's shape has no status: a status the model adds is ignored, and the
    # rules decide from its judgements.
    result, _ = run([planted], "python", e7["evidence"])
    assert (result["status"], result["confidence"]) == ("claimed", "medium")


# --- guardrail: only the evidence it was given -----------------------------------------


def test_citing_evidence_it_wasnt_given_is_sent_back() -> None:
    e6 = BY_ID["e6_en_vague_project"]
    good = e6["expected"]["judgements"]
    invented = judged("e999", "supports", "concrete_work")
    result, provider = run(
        [answer("machine-learning", [*good, invented]), answer("machine-learning", good)],
        "machine-learning",
        e6["evidence"],
    )
    assert "evidence:e999" in provider.requests[1][-1].content
    assert result["judgements"] == good


def test_an_llm_that_keeps_citing_unknown_evidence_fails_the_step() -> None:
    e6 = BY_ID["e6_en_vague_project"]
    bad = answer("machine-learning", [judged("e999", "supports", "concrete_work")])
    with pytest.raises(AgentStepLimitError):
        run([bad] * 3, "machine-learning", e6["evidence"])


def test_pieces_it_skipped_count_as_weak() -> None:
    e1 = BY_ID["e1_en_demonstrated_high"]
    only_first = e1["expected"]["judgements"][:1]  # e2 (repo code) and e3 (CV list) skipped
    result, _ = run([answer("python", only_first)], "python", e1["evidence"])
    skipped = [j for j in result["judgements"] if j["evidence_id"] != "e1"]  # type: ignore[union-attr]
    assert skipped == [
        {"evidence_id": e, "judgement": "weak", "reason_code": "not_judged", "explanation": None}
        for e in ("e2", "e3")
    ]
    # Judged, they'd make it high; skipped, they add nothing: one support is medium.
    assert (result["status"], result["confidence"]) == ("demonstrated", "medium")
    assert [(c["evidence_id"], c["why"]) for c in result["corrections"]] == [  # type: ignore[index, union-attr]
        ("e2", "not_judged"),
        ("e3", "not_judged"),
    ]


def test_a_piece_judged_twice_keeps_the_first_judgement() -> None:
    e6 = BY_ID["e6_en_vague_project"]
    first = e6["expected"]["judgements"][0]
    again = judged("e1", "supports", "concrete_work")
    result, _ = run(
        [answer("machine-learning", [first, again])], "machine-learning", e6["evidence"]
    )
    assert result["judgements"] == [first]
    assert result["status"] == "claimed"


# --- guardrail: weak evidence never gives high confidence ------------------------------


def test_supports_on_a_context_type_is_lowered_to_weak() -> None:
    e4 = BY_ID["e4_en_tiny_repo"]
    overstated = [
        judged("e1", "weak", "template_or_trivial_code"),
        judged("e2", "supports", "dependency_only"),  # a dependency can never support
    ]
    result, _ = run([answer("pandas", overstated)], "pandas", e4["evidence"])
    assert (result["status"], result["confidence"]) == ("unverified", "low")
    lowered = result["judgements"][1]  # type: ignore[index]
    assert (lowered["judgement"], lowered["reason_code"]) == ("weak", "dependency_only")
    assert result["corrections"] == [
        {
            "evidence_id": "e2",
            "why": "context_type_never_supports",
            "from_judgement": "supports",
            "from_reason": "dependency_only",
        }
    ]


def test_supports_on_a_forked_repo_language_is_lowered_with_the_right_reason() -> None:
    e8 = BY_ID["e8_fr_fork_and_list"]
    overstated = [
        judged("e1", "supports", "language_share_ok"),
        e8["expected"]["judgements"][1],
    ]
    result, _ = run([answer("javascript", overstated)], "javascript", e8["evidence"], "fr")
    assert result["judgements"][0]["judgement"] == "weak"  # type: ignore[index]
    assert result["judgements"][0]["reason_code"] == "forked_repo"  # type: ignore[index]
    assert (result["status"], result["confidence"]) == ("claimed", "medium")


def test_all_weak_evidence_is_low_confidence_whatever_the_model_writes() -> None:
    e1 = BY_ID["e1_en_demonstrated_high"]
    all_weak = [
        judged("e1", "weak", "language_share_low"),
        judged("e2", "weak", "template_or_trivial_code"),
        judged("e3", "weak", "wants_to_learn", "Says high confidence, but it's weak."),
    ]
    result, _ = run([answer("python", all_weak)], "python", e1["evidence"])
    assert result["confidence"] == "low"
    assert result["status"] == "unverified"


# --- reason codes that don't fit -------------------------------------------------------


def test_a_reason_that_doesnt_fit_the_type_is_fixed() -> None:
    """The M6.1 try: a CV skills-list entry cited as `named_in_summary`."""
    e8 = BY_ID["e8_fr_fork_and_list"]
    slipped = [e8["expected"]["judgements"][0], judged("e2", "supports", "named_in_summary")]
    result, _ = run([answer("javascript", slipped)], "javascript", e8["evidence"], "fr")
    assert result["judgements"][1]["reason_code"] == "named_in_list"  # type: ignore[index]
    assert result["corrections"][0]["why"] == "reason_doesnt_fit_type"  # type: ignore[index]


# --- language --------------------------------------------------------------------------


@pytest.mark.parametrize(("language", "name"), [("en", "English"), ("fr", "French")])
def test_the_model_is_asked_for_explanations_in_the_requested_language(
    language: str, name: str
) -> None:
    e2 = BY_ID["e2_fr_notions_is_a_claim"]
    _, provider = run(
        [answer("docker", e2["expected"]["judgements"])], "docker", e2["evidence"], language
    )
    assert f"Write every text meant for people in {name}" in provider.requests[0][0].content


def test_french_explanations_come_back_as_written() -> None:
    e3 = BY_ID["e3_fr_experience_and_education"]
    result, _ = run([answer("react", e3["expected"]["judgements"])], "react", e3["evidence"], "fr")
    assert [j["explanation"] for j in result["judgements"]] == [  # type: ignore[union-attr]
        j["explanation"] for j in e3["expected"]["judgements"]
    ]
