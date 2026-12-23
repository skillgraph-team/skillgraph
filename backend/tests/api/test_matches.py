"""Tests for the matching endpoints (M7.6). Needs the test database; no network.

The test user uploads the made-up English CV and builds a profile with the rules; the
curated postings are loaded and read by the rules.
- POST /matches matches with the rules against every posting and saves the results;
  GET /matches lists them strongest first; GET /matches/{id} gives each skill's group,
  the posting's words and the evidence it cites.
- Hidden skills aren't matched. Another user's match is never shown (404).
- POST /matches/{id}/agent-run runs System C in the background (a fake LLM answering
  by task) and saves the agent's match with its run's id.
"""

import json
import re
import uuid
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.api.matches import get_match_workflow
from app.api.runs import get_background_runs
from app.llm.types import ChatMessage, Reply
from app.main import app
from app.opportunities.extract import extract_with_rules
from app.opportunities.seed import SEED_FILE, load_seed, read_seed
from app.services.background_runs import BackgroundRuns
from app.services.find_internships_workflow import posting_candidates
from app.services.matching_workflow import match_opportunity_workflow
from app.skills.index import load_index
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import error_code, log_in, sign_up

CV = Path(__file__).resolve().parents[1] / "fixtures" / "cv" / "cv_en.pdf"
WAIT = 30.0
DATA = re.compile(r'<data from="context">\n(.*)\n</data>', re.DOTALL)
SUMMARY_FIELDS = {
    "opportunity",
    "posting_closed",  # M13.5
    "category",
    "score",
    "produced_by",
    "explained_by",
    "headline",
    "required_matched",
    "required_total",
    "top_matched",
    "top_gaps",
    "self_described_only",  # M18.5, M18.11
    "agent_run_id",
    "language",
    "updated_at",
}


@pytest.fixture
def postings(db_session: Session) -> None:
    load_taxonomy(db_session)
    load_seed(db_session, read_seed(SEED_FILE))
    db_session.flush()
    extract_with_rules(db_session, load_index(db_session))


def upload_and_build(client: TestClient) -> None:
    with CV.open("rb") as f:
        response = client.post("/sources/cv", files={"file": ("cv.pdf", f, "application/pdf")})
    assert response.status_code == 201, response.text
    assert client.post("/skills/build").status_code == 200


@pytest.fixture
def student(client: TestClient, postings: None) -> TestClient:
    sign_up(client, "owner@example.com")
    upload_and_build(client)
    return client


def python_match(client: TestClient) -> dict[str, Any]:
    """A match whose posting requires Python, which the CV lists."""
    return next(
        m for m in client.get("/matches").json()
        if any(s["skill_id"] == "python" for s in m["top_matched"])
    )  # fmt: skip


# --- System A: the rules -------------------------------------------------------------------


def test_post_matches_every_posting_with_the_rules(student: TestClient) -> None:
    response = student.post("/matches")
    assert response.status_code == 200, response.text
    items = response.json()
    assert len(items) == len(student.get("/opportunities").json())  # all have requirements
    assert set(items[0]) == SUMMARY_FIELDS
    assert {m["produced_by"] for m in items} == {"rules"}
    assert {m["explained_by"] for m in items} == {"rules"}
    order = {"strong": 0, "partial": 1, "weak": 2}
    ranks = [(order[m["category"]], -m["score"]) for m in items]
    assert ranks == sorted(ranks)
    assert student.get("/matches").json() == items


def test_matching_again_replaces_the_results(student: TestClient) -> None:
    first = student.post("/matches").json()
    again = student.post("/matches").json()
    assert len(again) == len(first)
    assert [m["opportunity"]["id"] for m in again] == [m["opportunity"]["id"] for m in first]


def test_matching_does_not_query_the_database_once_per_posting(
    student: TestClient, db_session: Session
) -> None:
    statements: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        statements.append(statement)

    connection = db_session.connection()
    event.listen(connection, "before_cursor_execute", record)
    try:
        first = student.post("/matches").json()
        assert len(statements) < len(first)
        statements.clear()
        student.post("/matches")
        assert len(statements) < len(first)
        statements.clear()
        assert len(posting_candidates(db_session)) == len(first)
        assert len(statements) < 5
    finally:
        event.remove(connection, "before_cursor_execute", record)


def test_the_detail_gives_each_skill_its_group_words_and_evidence(student: TestClient) -> None:
    student.post("/matches")
    match = python_match(student)
    response = student.get(f"/matches/{match['opportunity']['id']}")
    assert response.status_code == 200, response.text
    detail = response.json()
    assert set(detail) == SUMMARY_FIELDS | {
        "level_fits",
        "explanation",
        "next_step",
        "rules_explanation",
        "skills",
        "gaps",
        "recommendations",
    }
    python = next(s for s in detail["skills"] if s["skill_id"] == "python")
    assert python["group"] == "matched"
    assert python["names"] == {"en": "Python", "fr": "Python", "ar": "Python"}
    assert python["raw_text"], "the posting's own words"
    covering = python["via"] or "python"  # a Django project covers Python (T-262)
    if python["via"]:
        assert python["via_names"]["en"]
    own = {e["id"] for s in student.get("/skills").json() if s["skill_id"] == covering
           for e in s["evidence"]}  # fmt: skip
    assert python["evidence"]["id"] in own
    assert python["evidence"]["type"] == "cv_project"  # work before a list line
    assert python["evidence"]["quote"].startswith("Project: a library management app")
    assert python["evidence"]["language"] == "en"
    missing = [s for s in detail["skills"] if s["group"] == "missing"]
    assert all(s["evidence"] is None for s in missing)
    assert detail["rules_explanation"][0]["code"].startswith("summary_")
    assert detail["headline"] is None and detail["explanation"] is None


def test_the_detail_lists_the_gaps_most_important_first(student: TestClient) -> None:
    student.post("/matches")
    detail = student.get(f"/matches/{python_match(student)['opportunity']['id']}").json()
    gaps = detail["gaps"]
    assert gaps, "the posting asks for something the CV doesn't show"
    assert [g["priority"] for g in gaps] == list(range(1, len(gaps) + 1))
    importance = [g["importance"] for g in gaps]
    assert importance == sorted(importance, key=lambda i: i != "required")  # required first
    not_satisfied = {s["skill_id"] for s in detail["skills"]
                     if s["group"] in ("missing", "to_strengthen")}  # fmt: skip
    assert {g["skill_id"] for g in gaps} == not_satisfied
    first = gaps[0]
    assert first["raw_text"] and first["names"]["en"]
    assert first["kind"] in ("missing", "weak")


def test_hidden_skills_are_not_matched(student: TestClient) -> None:
    docker = next(s for s in student.get("/skills").json() if s["skill_id"] == "docker")
    student.post("/matches")
    asking = [
        m["opportunity"]["id"]
        for m in student.get("/matches").json()
        if any(
            s["skill_id"] == "docker" and s["group"] == "matched"
            for s in student.get(f"/matches/{m['opportunity']['id']}").json()["skills"]
        )
    ]
    assert asking, "some posting asks for Docker, which the CV lists"  # fmt: skip

    student.patch(f"/skills/{docker['id']}", json={"hidden": True})
    student.post("/matches")

    for opportunity_id in asking:
        skills = student.get(f"/matches/{opportunity_id}").json()["skills"]
        assert next(s for s in skills if s["skill_id"] == "docker")["group"] == "missing"


def test_a_user_without_skills_gets_weak_matches(client: TestClient, postings: None) -> None:
    sign_up(client, "new@example.com")
    items = client.post("/matches").json()
    assert items and {m["category"] for m in items} == {"weak"}


def test_another_users_match_is_never_shown(student: TestClient) -> None:
    student.post("/matches")
    opportunity_id = student.get("/matches").json()[0]["opportunity"]["id"]
    sign_up(student, "other@example.com")
    assert student.get("/matches").json() == []
    response = student.get(f"/matches/{opportunity_id}")
    assert response.status_code == 404
    assert error_code(response) == "not_found"
    log_in(student, "owner@example.com")
    assert student.get(f"/matches/{opportunity_id}").status_code == 200


def test_an_unknown_match_is_not_found(student: TestClient) -> None:
    response = student.get(f"/matches/{uuid.uuid4()}")
    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_matches_need_a_login(client: TestClient) -> None:
    assert client.get("/matches").status_code == 401
    assert client.post("/matches").status_code == 401


# --- System C: the agents, in the background ------------------------------------------------


class RecordedLLM:
    """The Matching Agent: keeps the rules' groups, writes three short English sentences."""

    name = "recorded"
    model = "fixture"

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        user = messages[1].content
        context = json.loads(DATA.search(user).group(1))  # type: ignore[union-attr]
        answer = {
            "skills": [
                {"skill_id": r["skill_id"], "group": r["rules_group"]}
                for r in context["requirements"]
            ],
            "category": "partial",
            "level_fits": "unknown",
            "headline": "Your CV lists Python, which this posting asks for.",
            "explanation": "Matched: Python, listed in your skills.",
            "next_step": "Show Python in a project of your own.",
        }
        return Reply(
            provider=self.name,
            model=self.model,
            text=json.dumps({"action": "final_answer", "answer": answer}),
            prompt_tokens=100,
            completion_tokens=20,
            source="cassette",
        )


@pytest.fixture
def background(db_session: Session) -> Iterator[BackgroundRuns]:
    """Runs on threads sharing the test connection; the workflow uses `RecordedLLM`."""
    connection = db_session.connection()
    executor = ThreadPoolExecutor(max_workers=1)
    runner = BackgroundRuns(
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"), executor
    )
    app.dependency_overrides[get_background_runs] = lambda: runner
    app.dependency_overrides[get_match_workflow] = lambda: (
        lambda opportunity_id: match_opportunity_workflow(opportunity_id, RecordedLLM)
    )
    yield runner
    executor.shutdown(wait=True)


def test_the_agents_match_one_posting_in_the_background(
    student: TestClient, background: BackgroundRuns
) -> None:
    student.post("/matches")
    opportunity_id = python_match(student)["opportunity"]["id"]

    response = student.post(f"/matches/{opportunity_id}/agent-run")

    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    run = student.get(f"/runs/{run_id}").json()
    assert run["status"] == "succeeded", run
    assert run["workflow"] == "match_opportunity"
    assert run["system"] == "multi_agent"
    assert run["language"] == "en"
    assert run["timeline"][-1]["recipient"] in ("orchestrator", "matching")
    detail = student.get(f"/matches/{opportunity_id}").json()
    assert detail["produced_by"] == "multi_agent"
    assert detail["explained_by"] == "agent"
    assert detail["agent_run_id"] == run_id
    assert detail["category"] == "partial"
    assert detail["headline"] == "Your CV lists Python, which this posting asks for."
    assert detail["next_step"]
    python = next(s for s in detail["skills"] if s["skill_id"] == "python")
    assert python["group"] == "matched"
    assert python["evidence"]["type"] == "cv_project"
    # the other postings keep their rules' match
    others = [m for m in student.get("/matches").json() if m["opportunity"]["id"] != opportunity_id]
    assert {m["produced_by"] for m in others} == {"rules"}


def agent_match(client: TestClient, background: BackgroundRuns) -> str:
    """Has the agents match a posting asking for Python; returns the posting's id."""
    client.post("/matches")
    opportunity_id: str = python_match(client)["opportunity"]["id"]
    run_id = client.post(f"/matches/{opportunity_id}/agent-run").json()["id"]
    background.futures[uuid.UUID(run_id)].result(timeout=WAIT)
    return opportunity_id


def test_matching_with_the_rules_keeps_an_agents_match_that_still_holds(
    student: TestClient, background: BackgroundRuns
) -> None:
    opportunity_id = agent_match(student, background)
    before = student.get(f"/matches/{opportunity_id}").json()

    student.post("/matches")
    assert student.get(f"/matches/{opportunity_id}").json() == before

    # A rebuild that finds the same gives the evidence new ids: the match still cites it.
    assert student.post("/skills/build").status_code == 200
    student.post("/matches")
    after = student.get(f"/matches/{opportunity_id}").json()
    assert after["headline"] == before["headline"]

    def cited(match: dict[str, Any]) -> dict[str, Any]:
        return {s["skill_id"]: s["evidence"] and s["evidence"]["quote"] for s in match["skills"]}

    assert cited(after) == cited(before) and any(cited(after).values())


def test_matching_with_the_rules_replaces_an_agents_match_in_another_language(
    student: TestClient, background: BackgroundRuns
) -> None:
    opportunity_id = agent_match(student, background)
    assert student.patch("/profile", json={"preferred_language": "fr"}).status_code == 200

    student.post("/matches")
    after = student.get(f"/matches/{opportunity_id}").json()
    assert (after["produced_by"], after["language"]) == ("rules", "fr")
    assert after["headline"] is None


def test_matching_with_the_rules_replaces_an_agents_match_the_profile_outgrew(
    student: TestClient, background: BackgroundRuns
) -> None:
    opportunity_id = agent_match(student, background)
    detail = student.get(f"/matches/{opportunity_id}").json()
    used = next(s["via"] or s["skill_id"] for s in detail["skills"] if s["group"] == "matched")
    skill = next(s for s in student.get("/skills").json() if s["skill_id"] == used)
    student.patch(f"/skills/{skill['id']}", json={"hidden": True})

    student.post("/matches")
    assert student.get(f"/matches/{opportunity_id}").json()["produced_by"] == "rules"


def test_agent_run_for_an_unknown_posting_is_not_found(
    student: TestClient, background: BackgroundRuns
) -> None:
    response = student.post(f"/matches/{uuid.uuid4()}/agent-run")
    assert response.status_code == 404
    assert error_code(response) == "not_found"


def test_agent_run_needs_the_postings_requirements(
    client: TestClient, db_session: Session, background: BackgroundRuns
) -> None:
    load_taxonomy(db_session)
    load_seed(db_session, read_seed(SEED_FILE))  # loaded, never read by any system
    db_session.flush()
    sign_up(client, "owner@example.com")
    opportunity_id = client.get("/opportunities").json()[0]["id"]
    response = client.post(f"/matches/{opportunity_id}/agent-run")
    assert response.status_code == 409
    assert error_code(response) == "no_requirements"
