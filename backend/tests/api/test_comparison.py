"""Comparing candidates against a posting (M14.4). Needs the test database; the LLM is
scripted (tests/llm/fakes.py), never the network.

Students and the employer come from test_candidates.py: ANA shares skills with
evidence (python demonstrated, postgresql claimed), BOB shares skills only (python
claimed). The posting asks for Python (required) and SQL (nice to have).
- The agent sees evidence summaries, never quotes, sources or the student's email.
- A clean answer is shown; one with a hiring verdict or a personal trait is dropped for
  the rules' explanation, saying which guardrail.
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
from tests.api.test_candidates import org, search  # noqa: F401, F811 (fixture)
from tests.api.test_profile import error_code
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
