"""Checks the golden examples and prompts in docs/design/prompts/ (M6.1), so they can't
drift from the evidence model before M6.2 / M6.3 turn them into agent tests.

- Profile examples: skill ids are on the skill list, quotes appear word for word in the
  source text (at most 300 characters), types are evidence types, `must_not_find` ids
  aren't expected.
- Evidence examples: every piece is judged exactly once, with a known reason code; the
  expected status and confidence are what app/skills/status_rules.py computes from the
  judgements (so they pass the guardrails); explanations are in the answer language.
- Both: 6-9 examples (8, plus a portfolio one since M12.9), at least two French ones,
  one injection case; each example in ONE language, the user's (input and answer alike,
  never Arabic: CVs are en / fr, D-030); the prompts state the rules every agent prompt
  must state.
No database needed: the skill list is read from its CSV.
"""

import csv
import json
import re
from pathlib import Path
from typing import Any, get_args

import pytest

from app.db.values import EvidenceType
from app.skills.status_rules import Link, compute, validate

ROOT = Path(__file__).resolve().parents[3]
PROMPTS = ROOT / "docs" / "design" / "prompts"
SKILLS_CSV = ROOT / "backend" / "app" / "skills" / "data" / "skills.csv"

# docs/design/evidence-model.md section 3.4.
REASON_CODES = {
    "concrete_work",
    "named_in_list",
    "named_in_summary",
    "vague_mention",
    "wants_to_learn",
    "certificate_match",
    "certificate_loose",
    "language_share_ok",
    "language_share_low",
    "not_owned_repo",
    "forked_repo",
    "code_uses_skill",
    "template_or_trivial_code",
    "dependency_only",
    "readme_only",
    "education_only",
    "added_by_user",
    "inferred_from_related",
    "assessment_passed",
    "assessment_failed",
}
PROFILE_TYPES = {
    "cv_skills_list",
    "cv_summary",
    "cv_experience",
    "cv_project",
    "cv_education",
    "manual_project",
    "portfolio_project",
}
ARABIC = re.compile(r"[؀-ۿ]")
FRENCH_HINTS = re.compile(r"[éèàçêù]|\b(le|la|les|des|une|est|pas)\b", re.IGNORECASE)


def load(name: str) -> list[dict[str, Any]]:
    data = json.loads((PROMPTS / name).read_text(encoding="utf-8"))
    return data["examples"]  # type: ignore[no-any-return]


PROFILE = load("profile_examples.json")
EVIDENCE = load("evidence_examples.json")
SKILL_IDS = {row["id"] for row in csv.DictReader(SKILLS_CSV.open(encoding="utf-8"))}


@pytest.mark.parametrize("examples", [PROFILE, EVIDENCE], ids=["profile", "evidence"])
def test_each_agent_has_6_to_9_examples_covering_the_required_cases(
    examples: list[dict[str, Any]],
) -> None:
    # 6-8 (M6.1), plus one for the portfolio source the Profile Agent reads since M12.9.
    assert 6 <= len(examples) <= 9
    assert len({e["id"] for e in examples}) == len(examples)
    assert sum(e["input_language"] == "fr" for e in examples) >= 2
    assert any("injection" in e["tags"] for e in examples)
    # One language per example: the user's preferred language, for what the agent reads
    # and what it writes (no English CV answered in Arabic). CVs are en / fr (D-030).
    for e in examples:
        assert e["answer_language"] == e["input_language"], e["id"]
        assert e["input_language"] in ("en", "fr"), e["id"]


# --- Profile Agent -------------------------------------------------------------------


@pytest.mark.parametrize("example", PROFILE, ids=[e["id"] for e in PROFILE])
def test_profile_example_is_consistent(example: dict[str, Any]) -> None:
    text = example["source"]["text"]
    findings = example["expected"]["findings"]
    assert findings, "every example finds something"
    for f in findings:
        assert f["skill_id"] in SKILL_IDS, f"{f['skill_id']} is not on the skill list"
        assert f["evidence_type"] in PROFILE_TYPES
        assert f["evidence_type"] in get_args(EvidenceType)
        assert f["quote"] in text, f"quote not copied word for word: {f['quote']!r}"
        assert len(f["quote"]) <= 300
        if f["section"] is not None:
            assert f["section"] in text.splitlines()
        if example["source"]["kind"] == "manual_project":
            assert f["evidence_type"] == "manual_project"
        if example["source"]["kind"] == "portfolio":
            assert f["evidence_type"] == "portfolio_project"
    expected_ids = {f["skill_id"] for f in findings}
    assert not expected_ids & set(example["must_not_find"])
    pairs = [(f["skill_id"], f["evidence_type"], f["quote"]) for f in findings]
    assert len(pairs) == len(set(pairs)), "no finding twice"


def test_off_list_skills_in_must_not_find_really_are_off_the_list() -> None:
    off_list = next(e for e in PROFILE if "off_list" in e["tags"])
    assert "elm" not in SKILL_IDS
    assert "elm" in off_list["must_not_find"]


# --- Evidence Evaluation Agent -------------------------------------------------------


def links(example: dict[str, Any]) -> list[Link]:
    by_id = {e["evidence_id"]: e for e in example["evidence"]}
    return [
        Link(
            evidence_id=j["evidence_id"],
            source_id=by_id[j["evidence_id"]]["source_id"],
            type=by_id[j["evidence_id"]]["type"],
            judgement=j["judgement"],
            reason_code=j["reason_code"],
            location=by_id[j["evidence_id"]]["location"],
        )
        for j in example["expected"]["judgements"]
    ]


@pytest.mark.parametrize("example", EVIDENCE, ids=[e["id"] for e in EVIDENCE])
def test_evidence_example_follows_the_evidence_model(example: dict[str, Any]) -> None:
    expected = example["expected"]
    assert example["skill_id"] in SKILL_IDS
    assert expected["skill_id"] == example["skill_id"]
    given = [e["evidence_id"] for e in example["evidence"]]
    judged = [j["evidence_id"] for j in expected["judgements"]]
    assert sorted(judged) == sorted(given), "each piece judged exactly once"
    for e in example["evidence"]:
        assert e["type"] in get_args(EvidenceType)
        assert len(e["quote"]) <= 300
    for j in expected["judgements"]:
        assert j["judgement"] in ("supports", "weak")
        assert j["reason_code"] in REASON_CODES

    computed = compute(links(example))
    assert (expected["status"], expected["confidence"]) == (computed.status, computed.confidence)
    validate(links(example), expected["status"], expected["confidence"])  # the guardrails


@pytest.mark.parametrize("example", EVIDENCE, ids=[e["id"] for e in EVIDENCE])
def test_evidence_explanations_are_in_the_answer_language(example: dict[str, Any]) -> None:
    texts = [j["explanation"] for j in example["expected"]["judgements"]]
    for text in texts:
        assert not ARABIC.search(text), text
        if example["answer_language"] == "fr":
            assert FRENCH_HINTS.search(text), text
        else:
            assert not FRENCH_HINTS.search(text), text


# --- the prompts ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["profile_agent.prompt.txt", "evidence_agent.prompt.txt", "opportunity_agent.prompt.txt"],
)
def test_prompts_state_the_shared_rules(name: str) -> None:
    prompt = (PROMPTS / name).read_text(encoding="utf-8")
    assert "DATA, NOT ORDERS" in prompt  # untrusted text is data (M5.2)
    assert "Never translate a quote" in prompt or "Quotes stay in their own language" in prompt
    assert "Arabic" not in prompt and not ARABIC.search(prompt)  # content is en / fr only


def test_the_evidence_prompt_never_allows_assessed_and_names_every_reason_code() -> None:
    prompt = (PROMPTS / "evidence_agent.prompt.txt").read_text(encoding="utf-8")
    assert 'Never "assessed"' in prompt
    # Status and confidence are computed by the rules from the judgements (M6.1 try).
    assert "compute the skill's status and confidence from your judgements" in prompt
    # inferred_from_related and assessment_* aren't the Evidence Agent's to give.
    for code in REASON_CODES - {"inferred_from_related", "assessment_passed", "assessment_failed"}:
        assert code in prompt, code
