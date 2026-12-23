"""The build asks the Evidence Agent only about what the rules can't decide (M18.8, D-049).

The first tests run `run_profile_agents` on given findings, without a database. The last
ones build and save a profile through the background runner (test database). No network: the
model is `RecordedLLM` (tests/services/test_build_profile_workflow.py).
"""

import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import RetryPolicy
from app.db.models import User
from app.db.values import EvidenceType
from app.services import build_profile_workflow as workflow
from app.services import run_log
from app.services.background_runs import BackgroundRuns
from app.services.build_profile_workflow import AgentProfileRun, AgentSource, run_profile_agents
from app.services.skill_profile import SkillView, list_skills
from app.skills.findings import Finding
from app.skills.taxonomy import load_taxonomy, read_taxonomy
from tests.db.factories import make_profile, make_source, make_user
from tests.services.test_build_profile_workflow import RecordedLLM, build

CLEAR = {"owned": True, "is_fork": False, "authored": True, "uses": 5, "code_lines": 40}
DOUBTFUL = {**CLEAR, "uses": 1}
SHARE = {"share": 80.0, "owned": True, "is_fork": False}
AGENT = "Recorded explanation"


def piece(skill_id: str, type_: EvidenceType, quote: str = "q", **location: Any) -> Finding:
    return Finding(type=type_, quote=quote, location=location, language="en", skill_ids=[skill_id])


def run_on(llm: RecordedLLM, *findings: Finding) -> AgentProfileRun:
    source = AgentSource(id=uuid.uuid4(), kind="github_repo", text="", language=None)
    budget = RunBudget(workflow.LIMITS)
    return run_profile_agents(
        [source],
        {source.id: list(findings)},
        catalogue_from_taxonomy(read_taxonomy()),
        llm=budget.client(llm),
        budget=budget,
        language="en",
        run_id=uuid.uuid4(),
        retry=RetryPolicy(max_attempts=1),
    )


def judged(run: AgentProfileRun, skill_id: str) -> dict[str, tuple[str, str, bool]]:
    """Type -> judgement, reason, and whether the agent explained it."""
    types = {d.draft_id: d.finding.type for d in run.drafts}
    links = run.links[skill_id]
    assert len({link.evidence_id for link in links}) == len(links)
    return {
        types[link.evidence_id]: (
            link.judgement,
            link.reason_code,
            (link.explanation or "").startswith(AGENT),
        )
        for link in links
    }


def test_when_the_rules_decide_everything_no_agent_is_called() -> None:
    llm = RecordedLLM(judging_fails=True)  # it would fail if it were asked
    run = run_on(
        llm,
        piece("python", "repo_language", **SHARE),
        piece("python", "repo_code", **CLEAR),
        piece("docker", "repo_readme"),
    )
    assert (run.outcome.status, run.outcome.steps, llm.tasks) == ("succeeded", [], [])
    assert judged(run, "python") == {
        "repo_language": ("supports", "language_share_ok", False),
        "repo_code": ("supports", "code_uses_skill", False),
    }
    assert judged(run, "docker") == {"repo_readme": ("weak", "readme_only", False)}
    assert run.judged_by_rules == ()  # nothing went wrong


def test_a_skill_keeps_the_agents_pieces_and_the_rules_pieces() -> None:
    llm = RecordedLLM()
    run = run_on(
        llm,
        piece("python", "cv_skills_list", "Python"),
        piece("python", "cv_education"),
        piece("python", "repo_code", **DOUBTFUL),
        piece("docker", "repo_dependency"),
    )
    assert llm.judged_types == {"cv_skills_list", "repo_code"}
    assert llm.batches == [["python"]]  # docker has nothing to ask about
    assert judged(run, "python") == {
        "cv_skills_list": ("supports", "named_in_list", True),
        "cv_education": ("weak", "education_only", False),
        "repo_code": ("supports", "code_uses_skill", True),
    }
    assert judged(run, "docker") == {"repo_dependency": ("weak", "dependency_only", False)}
    assert run.judged_by_rules == ()


def test_a_failed_batch_falls_back_and_only_its_skills_are_listed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workflow, "BATCH_SIZE", 1)
    run = run_on(
        RecordedLLM(failing_skills=frozenset({"python"})),
        piece("python", "cv_skills_list", "Python"),
        piece("python", "repo_code", **CLEAR),
        piece("sql", "cv_skills_list", "SQL"),
        piece("docker", "repo_readme"),
    )
    assert run.outcome.status == "partial"
    assert run.judged_by_rules == ("python",)  # docker never needed the agent
    assert judged(run, "python") == {
        "cv_skills_list": ("supports", "named_in_list", False),
        "repo_code": ("supports", "code_uses_skill", False),
    }
    assert judged(run, "sql") == {"cv_skills_list": ("supports", "named_in_list", True)}


# --- saved, through the background runner --------------------------------------------------------


@pytest.fixture
def student(db_session: Session) -> User:
    load_taxonomy(db_session)
    user = make_user(db_session)
    make_profile(db_session, user, github_username="sam")
    code = "from fastapi import FastAPI\n\napp = FastAPI()\n\n" + "".join(
        f'@app.get("/items{n}")\ndef items{n}():\n    return {n}\n\n' for n in range(5)
    )
    repo = {
        "owner": "sam",
        "name": "shop",
        "full_name": "sam/shop",
        "html_url": "https://github.com/sam/shop",
        "description": None,
        "is_fork": False,
        "is_archived": False,
        "default_branch": "main",
        "pushed_at": "2026-11-01T09:00:00Z",
        "topics": [],
        "languages": {"Python": 900},
        "language_shares": {"Python": 100.0},
        "code_files": [
            {"path": "main.py", "language": "Python", "content": code, "authored": True}
        ],
    }
    make_source(db_session, user, kind="github_repo", title="sam/shop", details=repo)
    db_session.flush()
    return user


@pytest.fixture
def runs(db_session: Session) -> Iterator[BackgroundRuns]:
    connection = db_session.connection()
    factory: Callable[[], Session] = lambda: Session(  # noqa: E731
        bind=connection, join_transaction_mode="create_savepoint"
    )
    executor = ThreadPoolExecutor(max_workers=1)  # one worker: the test connection is shared
    yield BackgroundRuns(factory, executor)
    executor.shutdown(wait=True)


def saved(session: Session, user: User) -> dict[str, SkillView]:
    session.expire_all()
    return {s.skill_id: s for s in list_skills(session, user)}


def test_a_profile_from_repos_only_is_saved_without_any_call(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    llm = RecordedLLM(judging_fails=True)
    run_id = build(runs, student, llm)

    view = run_log.get_run(db_session, student, run_id)
    assert (view.status, view.error, view.timeline, llm.tasks) == ("succeeded", None, [], [])
    assert view.result is not None and view.result["judged_by_rules"] == []
    skills = saved(db_session, student)
    assert {"python", "fastapi"} <= skills.keys()
    assert skills["fastapi"].status == "demonstrated"
    assert (skills["python"].status, skills["python"].confidence) == ("demonstrated", "high")
    # No agent answered, so the skills screen mustn't say "Built by the AI agents".
    assert {(s.produced_by, s.agent_run_id) for s in skills.values()} == {("rules", None)}


def test_a_skill_with_both_kinds_of_evidence_counts_all_of_it(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    make_source(
        db_session, student, kind="cv", title="cv.pdf", text="Skills\nFastAPI", language="en"
    )
    llm = RecordedLLM()
    run_id = build(runs, student, llm)

    fastapi = saved(db_session, student)["fastapi"]
    assert llm.judged_types == {"cv_skills_list"}
    assert (fastapi.produced_by, fastapi.agent_run_id) == ("multi_agent", run_id)
    assert (fastapi.status, fastapi.confidence) == ("demonstrated", "high")  # code and CV
    explained = {e.type: e.explanation is not None for e in fastapi.evidence}
    assert explained == {"cv_skills_list": True, "repo_code": False}
