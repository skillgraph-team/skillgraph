"""Tests for System C's matching of one profile with one posting (M7.5): the rules compare,
the Matching Agent explains. No database, no network: the LLM is a scripted fake.

- Matching takes one agent step: evidence was already judged when the profile was built,
  so a weak required skill isn't judged again (T-446).
- A Matching Agent that fails gives the rules' result, and the run ends `partial`.
"""

import json
import uuid
from typing import Any

from app.agents.evidence import EvidenceItem
from app.agents.matching import MatchSkill
from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.errors import ProviderUnavailableError
from app.opportunities.requirements import PostingRequirements, SkillRequirement
from app.services.matching_workflow import (
    LIMITS,
    AgentMatchRun,
    PostingInput,
    match_with_agents,
)
from app.skills.taxonomy import read_taxonomy
from tests.llm.fakes import ScriptedProvider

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


def posting(*skills: tuple[str, str]) -> PostingInput:
    reqs = [SkillRequirement(skill_id=s, importance=i, raw_text="Python, Git.")  # type: ignore[arg-type]
            for s, i in skills]  # fmt: skip
    return PostingInput(
        title="Backend intern",
        text="Required: Python, Git.",
        requirements=PostingRequirements(skills=reqs, experience=[], qualifications=[]),
    )


def explained(skills: list[dict[str, Any]], category: str = "strong") -> str:
    body = {
        "skills": skills,
        "category": category,
        "level_fits": "unknown",
        "headline": "You have the Python and Git this posting asks for.",
        "explanation": "Matched: Python, shown in your project. Git, listed in your CV.",
        "next_step": "Put the API project first in your application.",
    }
    return json.dumps({"action": "final_answer", "answer": body})


BOTH_MATCHED = [
    {"skill_id": "python", "group": "matched", "evidence_id": "e2"},
    {"skill_id": "git", "group": "matched", "evidence_id": "e1"},
]


def run(
    skills: list[MatchSkill],
    the_posting: PostingInput,
    script: list[str | Exception],
    parents: dict[str, set[str]] | None = None,
) -> tuple[AgentMatchRun, ScriptedProvider]:
    provider = ScriptedProvider(script)
    budget = RunBudget(LIMITS)
    result = match_with_agents(
        skills,
        the_posting,
        parents=parents or {},
        catalogue=CATALOGUE,
        llm=budget.client(provider),
        budget=budget,
        language="en",
        run_id=uuid.uuid4(),
        retry=RetryPolicy(max_attempts=1),
    )
    return result, provider


def groups(run: AgentMatchRun) -> dict[str, str]:
    assert run.result is not None
    return {s["skill_id"]: s["group"] for s in run.result["skills"]}  # type: ignore[index,call-overload,union-attr]


def test_the_only_agent_step_is_the_explanation_even_with_a_weak_required_skill() -> None:
    the_posting = posting(("python", "required"), ("git", "required"))
    answer = [BOTH_MATCHED[0], {"skill_id": "git", "group": "to_strengthen", "evidence_id": "e1"}]
    result, provider = run([PYTHON, GIT_HINT], the_posting, [explained(answer, "partial")])

    assert [(s.step_id, s.agent) for s in result.outcome.steps] == [("explain", "matching")]
    assert len(provider.requests) == 1
    assert result.outcome.status == "succeeded"
    assert groups(result) == {"python": "matched", "git": "to_strengthen"}
    assert result.result is not None and result.result["explained_by"] == "agent"
    # every message of the run belongs to it
    run_ids = {m.parent_task_id for s in result.outcome.steps for m in s.messages}
    assert run_ids == {result.outcome.run_id}


def test_a_failed_matching_agent_gives_the_rules_result() -> None:
    the_posting = posting(("python", "required"), ("git", "required"))
    result, _ = run(
        [PYTHON, GIT_HINT], the_posting,
        [ProviderUnavailableError("fake", "server_error")],
    )  # fmt: skip
    assert result.outcome.status == "partial"
    assert result.outcome.failed_optional == ["explain"]
    assert result.result is not None
    assert result.result["explained_by"] == "rules"
    assert result.result["category"] == result.rules.category
    assert result.result["headline"] is None
    assert groups(result) == {"python": "matched", "git": "to_strengthen"}
