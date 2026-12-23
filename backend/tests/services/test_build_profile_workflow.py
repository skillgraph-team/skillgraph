"""End-to-end test of the "Build profile" workflow (M6.4): from a test user with a CV to a
saved profile, through the background runner (M5.7), the orchestrator, both agents and
the save service. Needs the test database; no network.

The LLM is a fake provider that gives recorded answers by task:
- `find_skills` (Profile Agent): one skill the rules miss, described in the CV's
  experience ("set up the pipeline that builds and deploys the app" = CI/CD);
- `judge_skills` (Evidence Agent): each piece judged the way System A's `judge` does,
  with an explanation naming the piece; one call per batch of skills.
So the test checks the plumbing (what gets found, judged, saved and reported), not the
model's judgement (that's the evaluation's job).

`RecordedLLM(failing_skills={...})` makes the Evidence Agent's calls with those skills
fail, and `left_out={...}` leaves those skills out of its answer, to test the fallback to
the rules' judgement (issue #138).
"""

import json
import re
import threading
import uuid
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.evidence import EvidenceItem, evidence_context
from app.db.models import AgentRun, Evidence, Source, User, UserSkill, UserSkillEvidence
from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage, Reply
from app.services import build_profile_workflow as workflow
from app.services import run_log
from app.services.background_runs import BackgroundRuns
from app.services.build_profile_workflow import build_profile_workflow
from app.services.cv_evidence import cv_findings
from app.services.run_privacy import forget_runs
from app.services.skill_profile import build_profile, list_skills
from app.skills.code_finder import CODE_PIECES_PER_SKILL
from app.skills.index import load_index
from app.skills.judge import judge
from app.skills.taxonomy import load_taxonomy
from tests.db.factories import make_profile, make_source, make_user
from tests.services.test_self_test_evidence import make_quiz, take_quiz

PIPELINE = "Set up the pipeline that builds and deploys the app on every push."
CV = (
    "Skills\nPython, Docker\n\n"
    "Projects\nLibrary app: built a REST API with FastAPI and PostgreSQL.\n\n"
    f"Experience\n{PIPELINE}"
)
WAIT = 30.0
DATA = re.compile(r'<data from="context">\n(.*)\n</data>', re.DOTALL)


class RecordedLLM:
    """Answers by task, from the request's context data block (see the module doc)."""

    name = "recorded"
    model = "fixture"

    def __init__(
        self,
        *,
        judging_fails: bool = False,
        failing_skills: frozenset[str] = frozenset(),
        left_out: frozenset[str] = frozenset(),
    ) -> None:
        self.left_out = left_out
        self.batches: list[list[str]] = []
        self.judging_fails = judging_fails
        self.failing_skills = failing_skills
        self.tasks: list[str] = []
        self.judged_types: set[str] = set()
        self.judged_quotes: set[str] = set()
        self.read_kinds: list[str] = []
        self.lock = threading.Lock()

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        user = messages[1].content
        task = re.search(r"Task: (\w+)", user).group(1)  # type: ignore[union-attr]
        context = json.loads(DATA.search(user).group(1))  # type: ignore[union-attr]
        with self.lock:
            self.tasks.append(task)
        if task == "find_skills":
            with self.lock:
                self.read_kinds.append(context["source"]["kind"])
            findings = []
            if PIPELINE in context["source"]["text"]:
                findings.append(
                    {
                        "skill_id": "ci-cd",
                        "evidence_type": "cv_experience",
                        "quote": PIPELINE,
                        "section": "Experience",
                    }
                )
            answer = {"findings": findings}
        else:
            given = [s["skill_id"] for s in context["skills"]]
            if self.judging_fails or self.failing_skills & set(given):
                raise ProviderUnavailableError("recorded", "rate_limited")
            self.batches.append(given)
            answer = {
                "skills": [
                    {"skill_id": s["skill_id"], "judgements": self._judge(s["evidence"])}
                    for s in context["skills"]
                    if s["skill_id"] not in self.left_out
                ]
            }
        text = json.dumps({"action": "final_answer", "answer": answer})
        return Reply(
            provider=self.name,
            model=self.model,
            text=text,
            prompt_tokens=100,
            completion_tokens=20,
            source="cassette",
        )

    def _judge(self, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
        judgements = []
        for e in evidence:
            self.judged_types.add(e["type"])
            self.judged_quotes.add(e["quote"])
            judged = judge(e["type"], e["quote"], e["location"])
            judgements.append(
                {
                    "evidence_id": e["evidence_id"],
                    "judgement": judged.judgement,
                    "reason_code": judged.reason_code,
                    "explanation": f"Recorded explanation for {e['evidence_id']}.",
                }
            )
        return judgements


@pytest.fixture
def student(db_session: Session) -> User:
    load_taxonomy(db_session)
    user = make_user(db_session)
    make_profile(db_session, user)
    make_source(db_session, user, kind="cv", title="cv.pdf", text=CV, language="en")
    db_session.flush()
    return user


@pytest.fixture
def session_factory(db_session: Session) -> Callable[[], Session]:
    connection = db_session.connection()
    return lambda: Session(bind=connection, join_transaction_mode="create_savepoint")


@pytest.fixture
def runs(session_factory: Callable[[], Session]) -> Iterator[BackgroundRuns]:
    executor = ThreadPoolExecutor(max_workers=1)  # one worker: the test connection is shared
    yield BackgroundRuns(session_factory, executor)
    executor.shutdown(wait=True)


def build(runs: BackgroundRuns, user: User, llm: RecordedLLM) -> uuid.UUID:
    run_id = runs.start(
        user_id=user.id, workflow=build_profile_workflow(lambda: llm), language="en"
    )
    runs.futures[run_id].result(timeout=WAIT)
    return run_id


def skills(session: Session, user: User) -> dict[str, UserSkill]:
    session.expire_all()
    return {
        r.skill_id: r
        for r in session.scalars(select(UserSkill).where(UserSkill.user_id == user.id))
    }


def test_the_rules_miss_the_described_skill(db_session: Session, student: User) -> None:
    """The premise of the test: CI/CD comes from the Profile Agent, not the rules."""
    cv = db_session.scalars(select(Source).where(Source.user_id == student.id)).one()
    found = {s for f in cv_findings(cv, load_index(db_session)) for s in f.skill_ids}
    assert "ci-cd" not in found
    assert {"python", "docker", "fastapi", "postgresql"} <= found


def test_a_test_user_gets_a_saved_profile_built_by_the_agents(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    llm = RecordedLLM()
    run_id = build(runs, student, llm)

    view = run_log.get_run(db_session, student, run_id)
    assert view.status == "succeeded", view.error
    saved = skills(db_session, student)
    assert {"python", "docker", "fastapi", "postgresql", "ci-cd"} <= saved.keys()
    assert all(r.produced_by == "multi_agent" and r.agent_run_id == run_id for r in saved.values())

    # The skill only the agent found: its evidence and its judged link with the explanation.
    ci = saved["ci-cd"]
    assert (ci.status, ci.confidence) == ("demonstrated", "medium")
    link = db_session.scalars(
        select(UserSkillEvidence).where(UserSkillEvidence.user_skill_id == ci.id)
    ).one()
    evidence = db_session.get(Evidence, link.evidence_id)
    assert evidence is not None
    assert (evidence.type, evidence.quote) == ("cv_experience", PIPELINE)
    assert evidence.location == {"section": "Experience", "line": 8}
    assert (link.judgement, link.reason_code) == ("supports", "concrete_work")
    assert link.explanation is not None and link.explanation.startswith(
        "Recorded explanation for e"
    )

    # The skills API shows who built it, the run, and the agent's explanation (M6.5).
    view_ci = next(v for v in list_skills(db_session, student) if v.skill_id == "ci-cd")
    assert (view_ci.produced_by, view_ci.agent_run_id) == ("multi_agent", run_id)
    assert view_ci.evidence[0].explanation == link.explanation

    # What changed since the last build (there was none): everything is new.
    assert view.result is not None
    assert view.result["added"] == sorted(saved)
    assert (view.result["removed"], view.result["changed"]) == ([], [])

    # The plan: one Profile Agent call for the CV, then one Evidence Agent call per
    # batch of skills, every skill in exactly one batch.
    assert llm.tasks[0] == "find_skills"
    assert llm.tasks[1:] == ["judge_skills"] * len(llm.batches)
    assert len(llm.batches) < len(saved)
    assert sorted(s for batch in llm.batches for s in batch) == sorted(saved)
    agents = {e.recipient for e in view.timeline}
    assert agents == {"profile", "evidence"}


def test_a_typed_experience_entry_is_judged_by_the_agents_like_cv_experience(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    """M4.11: the rules find its skills, the Evidence Agents judge them; the location
    still says it was typed in the app."""
    from app.services.manual_experience import add_experience

    entry = add_experience(
        db_session,
        student,
        {"organization": "Acme", "role": "Intern", "description": "Built a cache with Redis."},
    )
    db_session.flush()

    run_id = build(runs, student, RecordedLLM())

    assert run_log.get_run(db_session, student, run_id).status == "succeeded"
    redis = skills(db_session, student)["redis"]
    assert (redis.status, redis.confidence) == ("demonstrated", "medium")
    link = db_session.scalars(
        select(UserSkillEvidence).where(UserSkillEvidence.user_skill_id == redis.id)
    ).one()
    evidence = db_session.get(Evidence, link.evidence_id)
    assert evidence is not None and evidence.type == "cv_experience"
    assert evidence.location["typed"] is True
    assert evidence.location["experience_id"] == str(entry.id)
    assert link.explanation is not None  # judged by an Evidence Agent, not the rules


def test_building_again_keeps_the_corrections_and_reports_no_changes(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    build(runs, student, RecordedLLM())
    first = skills(db_session, student)
    first["python"].hidden = True
    db_session.commit()

    run_id = build(runs, student, RecordedLLM())

    again = skills(db_session, student)
    assert again.keys() == first.keys()
    assert again["python"].hidden is True
    assert again["python"].id == first["python"].id  # updated in place
    result = run_log.get_run(db_session, student, run_id).result
    assert result is not None and result.pop("sources_fingerprint")  # for the re-sync
    assert result == {
        "added": [],
        "removed": [],
        "changed": [],
        "unchanged": len(again),
        "judged_by_rules": [],
    }


def test_a_rules_profile_built_before_shows_what_the_agents_changed(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    build_profile(db_session, student, today=date(2026, 11, 29))  # System A first
    db_session.commit()
    before = skills(db_session, student)
    assert "ci-cd" not in before

    run_id = build(runs, student, RecordedLLM())
    result = run_log.get_run(db_session, student, run_id).result
    assert result is not None
    assert result["added"] == ["ci-cd"]
    assert result["removed"] == []


def test_a_failed_run_leaves_the_saved_profile_as_it_was(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    build_profile(db_session, student, today=date(2026, 11, 29))
    db_session.commit()
    before = {
        s: (r.status, r.confidence, r.produced_by) for s, r in skills(db_session, student).items()
    }

    run_id = build(runs, student, RecordedLLM(judging_fails=True))

    run = db_session.get(AgentRun, run_id)
    assert run is not None
    assert run.status == "failed"
    assert run.error == {"code": "llm_unavailable", "step": "judge_1"}
    assert run.result is None
    after = {
        s: (r.status, r.confidence, r.produced_by) for s, r in skills(db_session, student).items()
    }
    assert after == before  # still System A's profile


def test_a_failed_batch_falls_back_to_the_rules_and_the_profile_is_saved(
    db_session: Session, student: User, runs: BackgroundRuns, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Issue #138: one Evidence Agent batch failing after its retries no longer throws
    the whole profile away. Its skills get the rules' judgement (no agent explanation),
    the run ends `partial`, and the run's result lists them."""
    monkeypatch.setattr(workflow, "BATCH_SIZE", 2)  # several batches for a small CV
    run_id = build(runs, student, RecordedLLM(failing_skills=frozenset({"python"})))

    run = db_session.get(AgentRun, run_id)
    assert run is not None
    assert run.status == "succeeded"  # how the run log saves a partial run
    assert run.error is not None and run.error["code"] == "optional_steps_failed"

    saved = skills(db_session, student)
    assert {"python", "docker", "fastapi", "postgresql", "ci-cd"} <= saved.keys()
    result = run_log.get_run(db_session, student, run_id).result
    assert result is not None
    by_rules = set(result["judged_by_rules"])
    assert "python" in by_rules and "ci-cd" not in by_rules
    assert len(by_rules) <= 2  # only the failed batch

    def links(skill_id: str) -> list[UserSkillEvidence]:
        return list(
            db_session.scalars(
                select(UserSkillEvidence).where(
                    UserSkillEvidence.user_skill_id == saved[skill_id].id
                )
            )
        )

    python = links("python")
    assert python and all(link.explanation is None for link in python)  # the rules' judgement
    for link in python:
        evidence = db_session.get(Evidence, link.evidence_id)
        assert evidence is not None
        judged = judge(evidence.type, evidence.quote, evidence.location)
        assert (link.judgement, link.reason_code) == (judged.judgement, judged.reason_code)
    assert all(link.explanation is not None for link in links("ci-cd"))  # still the agent's


def test_a_skill_the_agent_left_out_gets_the_rules_judgement(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    run_id = build(runs, student, RecordedLLM(left_out=frozenset({"python"})))

    view = run_log.get_run(db_session, student, run_id)
    assert view.status == "succeeded" and view.error is None
    assert view.result is not None and view.result["judged_by_rules"] == ["python"]
    python = next(v for v in list_skills(db_session, student) if v.skill_id == "python")
    assert python.evidence and all(e.explanation is None for e in python.evidence)


def test_batches_are_limited_in_skills_and_in_pieces_of_evidence() -> None:
    """The answer has one sentence per piece, and the model's answer length is limited."""

    def pieces(count: int) -> list[EvidenceItem]:
        return [
            EvidenceItem(evidence_id="e", source_id=None, type="repo_readme", quote="q",
                         language="en")
        ] * count  # fmt: skip

    many = workflow.BATCH_PIECES
    assert workflow.batches_of({f"s{i}": pieces(1) for i in range(9)}) == [
        [f"s{i}" for i in range(8)],
        ["s8"],
    ]
    assert workflow.batches_of({"a": pieces(1), "b": pieces(many), "c": pieces(many + 5)}) == [
        ["a"],
        ["b"],
        ["c"],  # a skill is never split, even over the limit
    ]


def test_a_profile_too_big_for_one_plan_is_built_not_refused(
    db_session: Session, student: User, runs: BackgroundRuns, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit fix: more than MAX_PLAN_STEPS batches (or text sources) made a plan the
    orchestrator refused, and the run crashed. The extra skills get the rules' judgement."""
    monkeypatch.setattr(workflow, "BATCH_SIZE", 1)
    monkeypatch.setattr(workflow, "MAX_PLAN_STEPS", 2)
    llm = RecordedLLM()
    run_id = build(runs, student, llm)

    run = db_session.get(AgentRun, run_id)
    assert run is not None and run.status == "succeeded"
    assert llm.tasks.count("judge_skills") == 2  # one LLM call per batch
    saved = skills(db_session, student)
    assert {"python", "docker", "fastapi", "postgresql", "ci-cd"} <= saved.keys()
    result = run_log.get_run(db_session, student, run_id).result
    assert result is not None and len(result["judged_by_rules"]) == len(saved) - 2


def test_when_every_batch_fails_nothing_falls_back(
    db_session: Session, student: User, runs: BackgroundRuns, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no batch judged by the agent there is nothing to add to the rules' own
    profile, so the run fails as before (see the test above it for what's kept)."""
    monkeypatch.setattr(workflow, "BATCH_SIZE", 2)
    run_id = build(runs, student, RecordedLLM(judging_fails=True))
    run = db_session.get(AgentRun, run_id)
    assert run is not None and run.status == "failed"
    assert run.error is not None and run.error["step"] == "judge_1"
    assert skills(db_session, student) == {}


def test_a_self_test_is_kept_and_never_judged_by_the_agents(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    """D-040 / M11.8: self-test evidence goes through System C judged by the rules only."""
    take_quiz(db_session, student, make_quiz(db_session, "git"), right=6)
    llm = RecordedLLM()

    build(runs, student, llm)

    git = skills(db_session, student)["git"]
    assert (git.status, git.produced_by) == ("claimed", "multi_agent")
    links = db_session.scalars(
        select(UserSkillEvidence).where(UserSkillEvidence.user_skill_id == git.id)
    ).all()
    assert [(link.judgement, link.reason_code) for link in links] == [
        ("supports", "self_test_passed")
    ]
    assert "self_test" not in llm.judged_types


def test_a_checked_certificate_link_is_judged_by_the_rules_only(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    """D-043 / M12.9: a checked or mismatched credential link is a fact, so those
    certificates never go to the Evidence Agent; an unchecked one still does."""
    checked = "AWS Certified Cloud Practitioner"
    unchecked = "Introduction to Docker"
    for title, status in ((checked, "checked"), (unchecked, "unchecked")):
        make_source(
            db_session, student, kind="certificate", title=title, text=title, language="en",
            details={"title": title, "link_status": status},
        )  # fmt: skip
    llm = RecordedLLM()

    build(runs, student, llm)

    assert checked not in llm.judged_quotes
    assert unchecked in llm.judged_quotes
    aws = skills(db_session, student)["aws"]
    reasons = db_session.scalars(
        select(UserSkillEvidence.reason_code).where(UserSkillEvidence.user_skill_id == aws.id)
    ).all()
    assert list(reasons) == ["certificate_link_checked"]
    assert (aws.status, aws.confidence) == ("claimed", "high")


def test_the_profile_agent_reads_a_portfolio(
    db_session: Session, student: User, runs: BackgroundRuns
) -> None:
    """M12.9: a portfolio's text goes to the Profile Agent like a CV's (D-043)."""
    text = "Bike map\nA web app in React with a MongoDB database."
    make_source(
        db_session, student, kind="portfolio", title="Sam's site", text=text, language="en",
        details={"url": "https://sam.example/", "pages": [{"url": "https://sam.example/",
                 "title": "Sam", "sections": [{"heading": "Bike map",
                 "text": "A web app in React with a MongoDB database."}]}]},
    )  # fmt: skip
    llm = RecordedLLM()

    build(runs, student, llm)

    assert sorted(llm.read_kinds) == ["cv", "portfolio"]
    assert "portfolio_project" in llm.judged_types  # the rules' findings, judged as usual
    assert {"react", "mongodb"} <= set(skills(db_session, student))


def test_a_rich_profile_with_code_fits_in_the_batches() -> None:
    """M18.3: ten repos whose code all shows the same skills. Each piece carries an excerpt
    (at most 900 characters), so a call must stay a reasonable size."""
    location = {"path": "app/routes.py", "excerpt": "x" * 900, "uses": 9, "authored": True,
                "owned": True, "is_fork": False, "repo": "sam/app"}  # fmt: skip
    piece = {"quote": "x" * 100, "language": "other"}
    code = [EvidenceItem(evidence_id="e", source_id=None, type="repo_code", location=location,
                         **piece)] * CODE_PIECES_PER_SKILL  # fmt: skip
    shares = [EvidenceItem(evidence_id="e", source_id=None, type="repo_language", **piece)] * 10
    evidence = {f"s{i}": code + (shares if i < 3 else []) for i in range(40)}

    batches = workflow.batches_of(evidence)
    assert len(batches) <= workflow.MAX_PLAN_STEPS
    sizes = [len(str(evidence_context({s: evidence[s] for s in batch}))) for batch in batches]
    assert max(sizes) < 40_000  # about 10,000 tokens
    assert sum(sizes) / 4 < workflow.LIMITS.max_tokens / 3


def test_a_build_is_not_saved_if_the_user_removes_their_github_data_meanwhile(
    db_session: Session, student: User, runs: BackgroundRuns, session_factory: Callable[[], Session]
) -> None:
    """M18.4: it was judged with repos that are gone."""

    class Interrupted(RecordedLLM):
        def complete(self, messages: Sequence[ChatMessage]) -> Reply:
            if not self.tasks:
                with session_factory() as session:
                    user = session.get(User, student.id)
                    assert user is not None
                    forget_runs(session, user, since=user.created_at)
                    session.commit()
            return super().complete(messages)

    build_profile(db_session, student)
    before = {s: r.status for s, r in skills(db_session, student).items()}

    run_id = build(runs, student, Interrupted())

    view = run_log.get_run(db_session, student, run_id)
    assert (view.status, view.result) == ("succeeded", None)
    after = skills(db_session, student)
    assert {s: r.status for s, r in after.items()} == before
    assert all(r.produced_by == "rules" for r in after.values())
