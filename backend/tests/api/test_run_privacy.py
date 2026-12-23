"""Tests for M18.4: when a user withdraws their GitHub consent, removes a repo or imports
another username, nothing of the repos stays in the agents' runs, reports and matches.
`MARK` stands for text read from a repo; no row of the user may hold it afterwards."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.runtime.messages import AgentMessage as Envelope
from app.agents.runtime.messages import TaskError
from app.agents.runtime.orchestrator import PlanResult, RunUsage, StepOutcome
from app.db.base import Base
from app.db.models import AgentMessage, AgentRun, Match, Source, User, UserSkillEvidence
from app.services import run_log
from app.services.run_log import without_content
from tests.api.test_added_repos import LISTING, add, cache, fake, student  # noqa: F401
from tests.api.test_github import import_github
from tests.api.test_profile import PASSWORD
from tests.db import factories as f
from tests.fixtures.github.fake_github import FakeGitHub

MARK = "QUOTE-FROM-A-REPO"
REPORT = {
    "language": "en",
    "postings_considered": 3,
    "read_by_agent": [],
    "matches": [
        {
            "opportunity_id": str(uuid.uuid4()),
            "title": "Backend intern",
            "category": "weak",
            "score": 0.2,
            "requirements_by": "rules",
            "explained_by": "agent",
            "headline": MARK,
            "gaps": [],
            "recommendations": [],
            "advised_by": None,
        }
    ],
}


def messages() -> list[Envelope]:
    pending = Envelope(
        sender="orchestrator",
        recipient="evidence",
        task="judge_skills",
        context={"evidence": [{"quote": MARK}]},
        expected_schema="evidence_batch_v1",
        language="en",
    )
    first = pending.start()
    retrying = first.retry(TaskError(code="invalid_answer", detail=MARK, retryable=True))
    return [pending, first, retrying, retrying.start().succeed({"explanation": MARK})]


def finished_run(
    session: Session, user: User, workflow: str, result: Any, **values: Any
) -> AgentRun:
    values = {"status": "succeeded", "finished_at": datetime.now(UTC)} | values
    run = f.make_run(session, user, workflow=workflow, result=result, **values)
    for number, message in enumerate(messages(), start=1):
        f.make_message(
            session, run, sequence=number, status=message.status, recipient=message.recipient,
            envelope=message.model_dump(mode="json"),
        )  # fmt: skip
    return run


@pytest.fixture
def runs(student: TestClient, db_session: Session) -> dict[str, uuid.UUID]:  # noqa: F811
    """A build, a report, an agent's match and an explained link, all quoting a repo; and
    a build from before the user allowed GitHub."""
    assert add(student).status_code == 200
    user = db_session.scalars(select(User)).one()
    before = datetime.now(UTC) - timedelta(days=30)
    old = finished_run(db_session, user, "build_profile", {"added": []}, finished_at=before)
    build = finished_run(db_session, user, "build_profile", {"added": ["python"]})
    report = finished_run(db_session, user, "find_internships", REPORT)
    f.make_match(
        db_session, user, f.make_opportunity(db_session), produced_by="multi_agent",
        agent_run_id=report.id, details={"explained_by": "agent", "headline": MARK, "skills": []},
    )  # fmt: skip
    project = f.make_source(db_session, user, kind="cv", title="cv.pdf")
    skill = f.make_user_skill(db_session, user, f.make_skill(db_session), agent_run_id=build.id)
    f.make_link(db_session, skill, f.make_evidence(db_session, user, project), explanation=MARK)
    db_session.commit()
    return {"old": old.id, "build": build.id, "report": report.id}


def rows_with_the_mark(session: Session) -> dict[str, int]:
    """Every table, every column: a copy nobody thought of shows up too."""
    session.expire_all()
    found: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        rows = [json.dumps(list(row), default=str) for row in session.execute(select(table))]
        if count := sum(MARK in row for row in rows):
            found[table.name] = count
    return found


def remove(how: str, client: TestClient, fake_github: FakeGitHub, session: Session) -> None:
    if how == "consent":
        assert client.delete("/profile/github-consent").status_code == 204
    elif how == "repo":
        source = session.scalars(select(Source).where(Source.title == "team/shop")).one()
        assert client.delete(f"/sources/{source.id}").status_code == 204
    elif how == "username":
        fake_github.answer(LISTING.replace("test-student", "other-student"), [])
        assert import_github(client, "other-student").status_code == 200


@pytest.mark.parametrize("how", ["consent", "repo", "username"])
def test_nothing_of_the_repos_stays(
    student: TestClient,  # noqa: F811
    fake: FakeGitHub,  # noqa: F811
    db_session: Session,
    runs: dict[str, uuid.UUID],
    how: str,
) -> None:
    assert rows_with_the_mark(db_session) == {
        "agent_messages": 12, "agent_runs": 1, "matches": 1, "user_skill_evidence": 1
    }  # fmt: skip

    remove(how, student, fake, db_session)

    # Only the run from before the consent keeps its content: it can't hold GitHub data.
    assert rows_with_the_mark(db_session) == {"agent_messages": 4}
    old = db_session.scalars(
        select(AgentMessage).where(AgentMessage.run_id == runs["old"]).order_by("sequence")
    ).first()
    assert old is not None and MARK in json.dumps(old.envelope)

    # The run page and the report still open.
    build = student.get(f"/runs/{runs['build']}").json()
    assert build["result"] == {"added": ["python"]}
    assert [e["status"] for e in build["timeline"]] == [
        "pending", "running", "retrying", "succeeded"
    ]  # fmt: skip
    assert build["timeline"][2]["error_code"] == "invalid_answer"
    report = student.get("/report")
    assert report.status_code == 200
    assert report.json()["report"]["matches"] == []


def test_emptied_messages_are_still_valid_envelopes() -> None:
    for message in messages():
        emptied = without_content(message.model_dump(mode="json"))
        assert MARK not in json.dumps(emptied)
        assert Envelope.model_validate(emptied).status == message.status


def test_a_run_still_going_saves_no_content_afterwards(
    student: TestClient, db_session: Session, runs: dict[str, uuid.UUID]  # noqa: F811
) -> None:  # fmt: skip
    user = db_session.scalars(select(User)).one()
    run = f.make_run(db_session, user, workflow="find_internships")
    db_session.commit()

    assert student.delete("/profile/github-consent").status_code == 204
    assert student.get(f"/runs/{run.id}").json()["stop_reason"] is None  # only a mark for us
    assert run_log.content_removed(db_session, run.id)
    step = StepOutcome(
        step_id="s", agent="evidence", optional=False, status="succeeded", messages=messages()
    )
    run_log.record_step(db_session, run, step, RunUsage())
    later = StepOutcome(
        step_id="t", agent="evidence", optional=False, status="succeeded", messages=messages()
    )
    result = PlanResult(run_id=run.id, status="succeeded", steps=[step, later], results={})
    run_log.finish_run(db_session, run, result)

    assert rows_with_the_mark(db_session) == {"agent_messages": 4}  # the old run's
    assert (run.status, run.stop_reason) == ("succeeded", None)
    assert len(run_log.get_run(db_session, user, run.id).timeline) == 8


def test_deleting_the_account_removes_everything(
    student: TestClient, db_session: Session, runs: dict[str, uuid.UUID], tmp_path: Path  # noqa: F811
) -> None:  # fmt: skip
    response = student.post("/account/delete", json={"password": PASSWORD})
    assert response.status_code == 204
    assert rows_with_the_mark(db_session) == {}


def test_another_users_runs_stay(
    student: TestClient, db_session: Session, runs: dict[str, uuid.UUID]  # noqa: F811
) -> None:  # fmt: skip
    other = f.make_user(db_session)
    finished_run(db_session, other, "find_internships", REPORT)
    db_session.commit()

    student.delete("/profile/github-consent")

    assert rows_with_the_mark(db_session) == {"agent_messages": 4 + 4, "agent_runs": 1}
    assert db_session.scalars(select(Match).where(Match.agent_run_id.is_not(None))).all() == []
    assert db_session.scalars(select(UserSkillEvidence)).all()
