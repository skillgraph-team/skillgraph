"""Tests for the "Find internships" workflow (M8.3), without a database: the Opportunity
Agent reads the best-ranked postings, the Evidence and Matching Agents match the best
ones, the Development Agent turns their gaps into next steps, and everything ends in one
report. The LLM is `RecordedAgents` (tests/fixtures/llm/recorded_agents.py), answering by
task, so no network.

- The full workflow runs the agents in the order of PROJECT_REPORT.md §5.2, passes the
  user's language to every agent, and produces a report with a next step for each gap.
- Postings the agent has already read aren't read again; at most MAX_READS are read and
  MAX_MATCHES matched.
- A failed reading keeps the rules' requirements, a failed Development Agent gives the
  rules' recommendations: the run is `partial`, the report still complete.
- A run limit stops the run: no report.
"""

import uuid

from app.agents.evidence import EvidenceItem
from app.agents.matching import MatchSkill
from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import RetryPolicy
from app.opportunities.requirements import PostingRequirements, SkillRequirement
from app.services.find_internships_workflow import (
    LIMITS,
    MAX_MATCHES,
    MAX_READS,
    InternshipsRun,
    PostingCandidate,
    find_internships,
)
from app.skills.taxonomy import read_taxonomy
from tests.fixtures.llm.recorded_agents import RecordedAgents

CATALOGUE = catalogue_from_taxonomy(read_taxonomy())
LIST = EvidenceItem(
    evidence_id="e1", source_id="cv", type="cv_skills_list", quote="Python, Git", language="en"
)
PROJECT = EvidenceItem(
    evidence_id="e2",
    source_id="cv",
    type="cv_project",
    quote="Built a REST API in Python.",
    language="en",
)
PYTHON = MatchSkill(skill_id="python", status="demonstrated", confidence="high",
                    evidence=[PROJECT, LIST])  # fmt: skip
GIT_HINT = MatchSkill(skill_id="git", status="unverified", confidence="low", evidence=[LIST])
SKILLS = [PYTHON, GIT_HINT]


def posting(title: str, text: str, rule_skills: list[str], read: bool = False) -> PostingCandidate:
    """`rule_skills`: what the rules found in the text (all required)."""
    reqs = [SkillRequirement(skill_id=s, importance="required", raw_text=s) for s in rule_skills]
    return PostingCandidate(
        id=uuid.uuid4(),
        title=title,
        text=text,
        requirements=PostingRequirements(skills=reqs, experience=[], qualifications=[]),
        read_by_agent=read,
    )


BACKEND = posting("Backend intern", "Required: Python, Git and Docker.", ["python", "git"])
DATA = posting("Data intern", "Required: Python and SQL.", ["python", "sql"])
IOS = posting("iOS intern", "Required: Swift.", ["swift"])
WEB = posting("Web intern", "Required: JavaScript and React.", ["javascript", "react"])


def run(
    postings: list[PostingCandidate],
    llm: RecordedAgents,
    *,
    language: str = "en",
    limits: RunLimits = LIMITS,
) -> InternshipsRun:
    budget = RunBudget(limits)
    return find_internships(
        SKILLS,
        postings,
        parents={},
        catalogue=CATALOGUE,
        llm=budget.client(llm),
        budget=budget,
        language=language,  # type: ignore[arg-type]
        run_id=uuid.uuid4(),
        retry=RetryPolicy(max_attempts=1),
    )


def test_the_full_workflow_produces_a_report_in_the_users_language() -> None:
    llm = RecordedAgents("fr")
    result = run([BACKEND, DATA, IOS, WEB], llm, language="fr")

    assert result.outcome.status == "succeeded"
    agents = [s.agent for s in result.outcome.steps]
    # PROJECT_REPORT.md §5.2: read the postings, match (with the evidence re-check),
    # then the next steps
    first = {a: agents.index(a) for a in ("opportunity", "matching", "development")}
    assert first["opportunity"] < first["matching"] < first["development"]
    assert agents.count("opportunity") == 4  # every posting is unread, 4 <= MAX_READS
    assert agents.count("matching") == MAX_MATCHES == 3
    assert "evidence" in agents  # git is a weak required skill somewhere
    languages = {m.language for s in result.outcome.steps for m in s.messages}
    assert languages == {"fr"}
    run_ids = {m.parent_task_id for s in result.outcome.steps for m in s.messages}
    assert run_ids == {result.outcome.run_id}

    report = result.report
    assert report is not None
    assert report.language == "fr"
    assert report.postings_considered == 4
    assert len(report.matches) == 3
    assert set(report.read_by_agent) == {str(p.id) for p in (BACKEND, DATA, IOS, WEB)}
    for match in report.matches:
        assert match.requirements_by == "multi_agent"
        assert match.explained_by == "agent"
        assert match.headline and match.headline.startswith("Votre CV")
        assert [r.skill_id for r in match.recommendations] == [
            g.skill_id for g in match.gaps[: len(match.recommendations)]
        ]
        assert all(r.written_by == "agent" for r in match.recommendations)
        assert match.advised_by == ("agent" if match.gaps else None)
    # the Opportunity Agent read Docker, which the rules missed
    backend = next(m for m in report.matches if m.opportunity_id == str(BACKEND.id))
    assert "docker" in [g.skill_id for g in backend.gaps]
    docker = next(r for r in backend.recommendations if r.skill_id == "docker")
    assert docker.project_idea and docker.project_idea.startswith("Réalisez")
    assert docker.resources and docker.resources[0].url.startswith("https://")


def test_the_report_lists_the_strongest_matches_first() -> None:
    result = run([IOS, WEB, BACKEND, DATA], RecordedAgents())
    assert result.report is not None
    titles = [m.title for m in result.report.matches]
    # Python is demonstrated: the two Python postings come before the others
    assert set(titles[:2]) == {"Backend intern", "Data intern"}
    scores = [m.score or 0 for m in result.report.matches]
    categories = [m.category for m in result.report.matches]
    assert categories == sorted(categories, key=["strong", "partial", "weak"].index)
    assert len(scores) == 3


def test_postings_already_read_are_not_read_again() -> None:
    found = ["python", "git", "docker"]
    read = posting("Backend intern", "Required: Python, Git and Docker.", found, read=True)
    llm = RecordedAgents()
    result = run([read, DATA], llm)
    reads = [s for s in result.outcome.steps if s.agent == "opportunity"]
    assert len(reads) == 1
    assert reads[0].messages[0].context["posting"] == {"text": DATA.text}  # type: ignore[comparison-overlap]
    assert result.report is not None
    assert result.report.read_by_agent == [str(DATA.id)]
    assert set(result.read) == {DATA.id}


def test_at_most_max_reads_postings_are_read_and_max_matches_matched() -> None:
    many = [posting(f"Intern {i}", "Required: Python.", ["python"]) for i in range(MAX_READS + 3)]
    result = run(many, RecordedAgents())
    agents = [s.agent for s in result.outcome.steps]
    assert agents.count("opportunity") == MAX_READS
    assert agents.count("matching") == MAX_MATCHES
    assert result.report is not None
    assert result.report.postings_considered == MAX_READS + 3
    assert len(result.report.matches) == MAX_MATCHES


def test_a_failed_reading_keeps_the_rules_requirements() -> None:
    result = run([BACKEND, DATA], RecordedAgents(fail_tasks={"extract_requirements"}))
    assert result.outcome.status == "partial"
    assert result.read == {}
    assert result.report is not None
    assert result.report.read_by_agent == []
    assert {m.requirements_by for m in result.report.matches} == {"rules"}
    backend = next(m for m in result.report.matches if m.opportunity_id == str(BACKEND.id))
    assert "docker" not in [g.skill_id for g in backend.gaps]  # the rules missed it


def test_a_failed_development_agent_gives_the_rules_recommendations() -> None:
    result = run([BACKEND, DATA], RecordedAgents(fail_tasks={"suggest_next_steps"}))
    assert result.outcome.status == "partial"
    assert result.report is not None
    advised = [m for m in result.report.matches if m.gaps]
    assert advised
    for match in advised:
        assert match.advised_by == "rules"
        assert {r.written_by for r in match.recommendations} == {"rules"}
        assert all(r.project_idea is None for r in match.recommendations)
        assert len(match.recommendations) == min(len(match.gaps), 5)


def test_a_run_limit_stops_the_run_without_a_report() -> None:
    tight = RunLimits(max_llm_calls=1, max_tokens=LIMITS.max_tokens, max_seconds=60)
    result = run([BACKEND, DATA], RecordedAgents(), limits=tight)
    assert result.outcome.status == "stopped"
    assert result.outcome.stop_reason == "max_llm_calls"
    assert result.report is None


def test_no_postings_gives_an_empty_report() -> None:
    llm = RecordedAgents()
    result = run([], llm)
    assert result.outcome.status == "succeeded"
    assert llm.requests == []
    assert result.report is not None
    assert result.report.matches == []
