"""Tests for System B's "Find internships" (M8.5), without a database: one single-agent
step per shortlisted posting, the same report shape as System C, the same limits. The
LLM is `RecordedAgents` (tests/fixtures/llm/recorded_agents.py), answering by task.

- It produces a valid report: MAX_MATCHES matches, strongest first, each with gaps and
  a next step per gap, in the user's language; one `single_agent` step per posting.
- A failed answer gives that posting the rules' result for every part (`partial`).
- A run limit stops the run: no report.
"""

import uuid

from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import RetryPolicy
from app.services.find_internships_workflow import LIMITS, MAX_MATCHES, InternshipReport
from app.services.single_agent_workflow import SingleRun, find_internships_single
from tests.fixtures.llm.recorded_agents import RecordedAgents
from tests.services.test_find_internships_workflow import (
    BACKEND,
    CATALOGUE,
    DATA,
    IOS,
    SKILLS,
    WEB,
)

POSTINGS = [BACKEND, DATA, IOS, WEB]


def run(llm: RecordedAgents, *, language: str = "en", limits: RunLimits = LIMITS) -> SingleRun:
    budget = RunBudget(limits)
    return find_internships_single(
        SKILLS,
        POSTINGS,
        parents={},
        catalogue=CATALOGUE,
        llm=budget.client(llm),
        budget=budget,
        language=language,  # type: ignore[arg-type]
        run_id=uuid.uuid4(),
        retry=RetryPolicy(max_attempts=1),
    )


def test_one_agent_produces_a_valid_report_in_the_users_language() -> None:
    llm = RecordedAgents("fr")
    result = run(llm, language="fr")

    assert result.outcome.status == "succeeded"
    steps = result.outcome.steps
    assert [s.agent for s in steps] == ["single_agent"] * MAX_MATCHES
    assert [s.step_id for s in steps] == ["posting_1", "posting_2", "posting_3"]
    assert llm.requests == ["find_internship_match"] * MAX_MATCHES  # one call per posting
    assert {m.language for s in steps for m in s.messages} == {"fr"}

    report = result.report
    assert report is not None
    InternshipReport.model_validate(report.model_dump(mode="json"))  # the same shape as C's
    assert report.language == "fr"
    assert report.postings_considered == 4
    assert len(report.matches) == MAX_MATCHES
    titles = [m.title for m in report.matches]
    assert set(titles[:2]) == {"Backend intern", "Data intern"}
    for m in report.matches:
        assert m.explained_by == "agent"
        assert m.headline and m.headline.startswith("Votre CV")
        assert m.requirements_by == "single_agent"
        assert [r.skill_id for r in m.recommendations] == [g.skill_id for g in m.gaps][:5]
    backend = next(m for m in report.matches if m.title == "Backend intern")
    assert "docker" in [g.skill_id for g in backend.gaps]  # read by the agent, not the rules
    assert [r.skill_id for r in backend.rechecked] == ["git"]
    assert backend.advised_by == "agent"


def test_a_failed_answer_gives_the_rules_result_for_that_posting() -> None:
    result = run(RecordedAgents(fail_tasks={"find_internship_match"}))
    assert result.outcome.status == "partial"
    assert result.outcome.failed_optional == ["posting_1", "posting_2", "posting_3"]
    assert result.report is not None
    for m in result.report.matches:
        assert (m.requirements_by, m.explained_by) == ("rules", "rules")
        assert m.headline is None
        assert all(r.written_by == "rules" for r in m.recommendations)
        assert m.advised_by == ("rules" if m.gaps else None)
    assert result.report.read_by_agent == []


def test_a_run_limit_stops_the_run_without_a_report() -> None:
    tight = RunLimits(max_llm_calls=1, max_tokens=LIMITS.max_tokens, max_seconds=60)
    result = run(RecordedAgents(), limits=tight)
    assert result.outcome.status == "stopped"
    assert result.outcome.stop_reason == "max_llm_calls"
    assert result.report is None
