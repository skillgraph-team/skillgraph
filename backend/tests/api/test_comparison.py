"""Comparing candidates against a posting (M14.4). Needs the test database; the LLM is
scripted (tests/llm/fakes.py), never the network.

Students and the employer come from test_candidates.py: ANA shares skills with
evidence (python demonstrated, postgresql claimed), BOB shares skills only (python
claimed). The posting asks for Python (required) and SQL (nice to have).
- The agent sees evidence summaries, never quotes, sources or the student's email.
- A clean answer is shown; one with a hiring verdict or a personal trait is dropped for
  the rules' explanation, saying which guardrail.
- A demonstrated skill only the candidate describes is marked for the agent and on the row,
  and a text that calls it shown is dropped; with an older consent, none of this is known.
- Each compared candidate is audited as viewed; bad requests are refused.
"""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.candidates import get_comparison_provider
from app.db.models import AuditEntry, Opportunity
from app.main import app
from app.services import candidate_comparison
from tests.api.test_candidates import (  # noqa: F401 (org: fixture)
    CAM,
    EMPLOYER,
    OLD_TEXT,
    agree,
    give,
    org,
    search,
    user,
)
from tests.api.test_profile import error_code, log_in, sign_up
from tests.db.factories import make_opportunity, make_requirement
from tests.llm.fakes import ScriptedProvider

Org = dict[str, Any]
"""The `org` fixture's value (test_candidates.py)."""


def answer(headline: str, explanation: str, next_step: str) -> str:
    body = {
        "skills": [
            {"skill_id": "python", "group": "matched"},
            {"skill_id": "sql", "group": "to_strengthen"},
        ],
        "category": "partial",
        "level_fits": "unknown",
        "headline": headline,
        "explanation": explanation,
        "next_step": next_step,
    }
    return json.dumps({"action": "final_answer", "answer": body})


CLEAN = answer(
    "The candidate shows Python in a GitHub repository.",
    "Matched: Python, shown in a GitHub repository, 2026-12. To strengthen: SQL, claimed only.",
    "Ask about the database work in the repository.",
)


@pytest.fixture
def posting(db_session: Session) -> Opportunity:
    row = make_opportunity(db_session, title="Data intern")
    make_requirement(db_session, row, skill_id="python", importance="required")
    make_requirement(db_session, row, skill_id="sql", importance="nice_to_have", raw_text="SQL")
    return row


def compare(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
    script: list[str],
    **body: Any,
):  # type: ignore[no-untyped-def]
    provider = ScriptedProvider(script)
    app.dependency_overrides[get_comparison_provider] = lambda: provider
    codes = body.pop("codes", None) or [
        c["code"] for c in search(client, org, skill="python").json()
    ]
    response = client.post(
        f"/organizations/{org['id']}/candidates/compare",
        json={"posting_id": str(posting.id), "codes": codes, "language": "en"} | body,
    )
    return response, provider


def test_clean_explanations_are_shown_with_a_summary_table(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
) -> None:
    response, _ = compare(client, org, posting, [CLEAN, CLEAN])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["posting"]["title"] == "Data intern"
    ana, bob = body["candidates"]
    assert ana["level"] == "skills_with_evidence" and bob["level"] == "skills"
    assert ana["explained_by"] == "agent" and ana["guardrails"] == []
    assert ana["headline"] == "The candidate shows Python in a GitHub repository."
    assert [s["skill_id"] for s in ana["matched"]] == ["python"]
    assert [s["skill_id"] for s in ana["to_strengthen"]] == ["sql"]
    assert "evidence_id" not in json.dumps(body)


def test_the_agent_never_sees_quotes_sources_or_identity(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
) -> None:
    _, provider = compare(client, org, posting, [CLEAN, CLEAN])
    seen = json.dumps([m.content for request in provider.requests for m in request])
    for secret in ("secret quote", "@example.com", '\\"s0\\"', "cv.pdf"):
        assert secret not in seen
    assert "github_repo, 20" in seen  # ANA's evidence, as a summary
    assert "employer" in seen  # the audience marker


@pytest.mark.parametrize(
    ("headline", "guardrail"),
    [
        ("We recommend you hire this candidate.", "verdict"),
        ("A young candidate who knows Python.", "personal_trait"),
    ],
)
def test_a_verdict_or_personal_trait_falls_back_to_the_rules(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
    headline: str,
    guardrail: str,
) -> None:
    bad = answer(headline, "Matched: Python.", "Ask about the repository.")
    response, _ = compare(client, org, posting, [CLEAN, bad])
    ana, bob = response.json()["candidates"]
    assert ana["explained_by"] == "agent"
    assert bob["explained_by"] == "rules" and bob["guardrails"] == [guardrail]
    assert (bob["headline"], bob["explanation"], bob["next_step"]) == (None, None, None)
    assert bob["rules_explanation"], "the rules' codes are shown instead"


def test_a_failed_agent_falls_back_to_the_rules(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
) -> None:
    response, _ = compare(client, org, posting, [CLEAN, *(["not json"] * 6)])
    bob = response.json()["candidates"][1]
    assert bob["explained_by"] == "rules" and bob["guardrails"] == []


def test_each_compared_candidate_is_audited(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
    db_session: Session,
) -> None:
    compare(client, org, posting, [CLEAN, CLEAN])
    viewed = db_session.scalars(
        select(AuditEntry).where(AuditEntry.action == "profile_viewed")
    ).all()
    assert len(viewed) == 2
    assert all(e.details["posting_id"] == str(posting.id) for e in viewed)


def test_bad_requests_are_refused(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
    db_session: Session,
) -> None:
    code = search(client, org, skill="python").json()[0]["code"]
    one, _ = compare(client, org, posting, [], codes=[code])
    assert one.status_code == 422
    twice, _ = compare(client, org, posting, [], codes=[code, code])
    assert twice.status_code == 422
    unknown, _ = compare(client, org, posting, [], codes=[code, "C-0000000000"])
    assert unknown.status_code == 404 and unknown.json()["detail"]["code"] == "candidate_not_found"
    posting.status = "pending"
    db_session.flush()
    hidden, _ = compare(client, org, posting, [])
    assert hidden.status_code == 404 and hidden.json()["detail"]["code"] == "not_found"


def test_comparing_counts_every_candidate_against_the_daily_views(
    client: TestClient,
    org: Org,  # noqa: F811
    posting: Opportunity,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Audit fix: the cap was checked once, then 2 to 5 views were written."""
    monkeypatch.setattr(candidate_comparison, "VIEWS_PER_DAY", 1)
    response, _ = compare(client, org, posting, [CLEAN, CLEAN])
    assert response.status_code == 429 and error_code(response) == "rate_limited"


# --- a skill only the candidate describes (D-051) ---------------------------------------------

EVE = "eve@example.com"
MARK = "only_candidate_describes"
SAYS_SO = answer(
    "The candidate covers the main requirement.",
    "Matched: Python, described by the candidate. To strengthen: SQL, only a hint.",
    "Ask the candidate to explain a project that uses Python.",
)


@pytest.fixture
def described(client: TestClient, org: Org, db_session: Session) -> Org:  # noqa: F811
    """EVE: python demonstrated by a CV project alone, sharing `skills`. Only she and ANA
    (python from code) have it demonstrated."""
    sign_up(client, EVE)
    eve = user(db_session, EVE)
    give(db_session, eve, "python", ["cv_project"], status="demonstrated")
    agree(db_session, eve, "skills")
    log_in(client, EMPLOYER)
    return org


def compare_two(
    client: TestClient, org: Org, posting: Opportunity, script: list[str]  # noqa: F811
):  # type: ignore[no-untyped-def]  # fmt: skip
    """ANA, then EVE."""
    cards = search(client, org, skill="python", min_status="demonstrated").json()
    codes = [c["code"] for c in sorted(cards, key=lambda c: c["level"] == "skills")]
    response, provider = compare(client, org, posting, script, codes=codes)
    assert response.status_code == 200, response.text
    return response.json()["candidates"], provider


def test_the_agent_and_the_row_know_what_only_the_candidate_describes(
    client: TestClient, described: Org, posting: Opportunity
) -> None:
    (ana, eve), provider = compare_two(client, described, posting, [CLEAN, SAYS_SO])
    first, second = (request[1].content for request in provider.requests)
    assert MARK not in first and MARK in second
    assert eve["explained_by"] == "agent" and eve["guardrails"] == []
    for row, expected in ((ana, False), (eve, True)):
        [python] = row["matched"]
        assert (python["status"], python["self_described"]) == ("demonstrated", expected)


def test_a_text_that_calls_it_shown_is_dropped(
    client: TestClient, described: Org, posting: Opportunity
) -> None:
    (ana, eve), _ = compare_two(client, described, posting, [CLEAN, CLEAN])
    assert ana["explained_by"] == "agent"  # the same text is true of ANA
    assert eve["explained_by"] == "rules" and eve["guardrails"] == ["self_described"]
    assert eve["headline"] is None and eve["matched"][0]["self_described"] is True


def test_with_an_older_consent_the_comparison_says_nothing_about_it(
    client: TestClient, described: Org, posting: Opportunity, db_session: Session
) -> None:
    agree(db_session, user(db_session, EVE), "skills", at=OLD_TEXT)
    (_, eve), provider = compare_two(client, described, posting, [CLEAN, CLEAN])
    assert all(MARK not in request[1].content for request in provider.requests)
    assert eve["explained_by"] == "agent" and eve["guardrails"] == []
    [python] = eve["matched"]
    assert (python["status"], python["self_described"]) == ("demonstrated", None)


def test_a_missing_skill_has_no_status_and_no_mark(
    client: TestClient, org: Org, posting: Opportunity, db_session: Session  # noqa: F811
) -> None:  # fmt: skip
    agree(db_session, user(db_session, CAM), "skills")
    codes = [c["code"] for c in search(client, org, skill="python").json()]
    response, _ = compare(client, org, posting, [CLEAN] * 3, codes=codes)
    missing = [s for c in response.json()["candidates"] for s in c["missing"]]
    assert missing and all((s["status"], s["self_described"]) == (None, None) for s in missing)
