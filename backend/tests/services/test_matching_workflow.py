"""Tests for System C's matching of one profile with one posting (M7.5): the rules compare,
the Evidence Agent re-checks weak required skills through the orchestrator, the Matching
Agent explains. No database, no network: the LLM is a scripted fake, answering in the
order the calls are made (re-checks first, then the explanation).

- A weak required skill is re-checked; the new status replaces the old one before the
  Matching Agent sees the requirements (here: Git goes from a hint to listed, so matched).
- Only required skills are re-checked, a narrower skill is re-checked for the broader
  one it covers, and at most MAX_RECHECKS per match.
- A re-check that fails keeps the old values; a Matching Agent that fails gives the
  rules' result. Both end the run `partial`, not failed.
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
    MAX_RECHECKS,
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


def judged(skill_id: str, evidence_id: str = "e1") -> str:
    body = {
        "skill_id": skill_id,
        "judgements": [
            {"evidence_id": evidence_id, "judgement": "supports", "reason_code": "named_in_list"}
        ],
    }
    return json.dumps({"action": "final_answer", "answer": body})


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


def test_a_weak_required_skill_is_rechecked_before_the_explanation() -> None:
    the_posting = posting(("python", "required"), ("git", "required"))
    script: list[str | Exception] = [judged("git"), explained(BOTH_MATCHED)]
    result, provider = run([PYTHON, GIT_HINT], the_posting, script)

    assert [s.step_id for s in result.outcome.steps] == ["recheck_1", "explain"]
    assert [s.agent for s in result.outcome.steps] == ["evidence", "matching"]
    assert result.outcome.status == "succeeded"
    assert [(r.skill_id, r.before_status, r.after_status) for r in result.rechecked] == [
        ("git", "unverified", "claimed")
    ]
    # the Matching Agent saw git as matched, so keeping it matched isn't an upgrade
    assert '"rules_group": "matched"' in provider.requests[1][1].content.replace("\n", "")
    assert groups(result) == {"python": "matched", "git": "matched"}
    assert result.result is not None and result.result["category"] == "strong"
    assert result.result["corrections"] == []
    # every message of the run belongs to it
    run_ids = {m.parent_task_id for s in result.outcome.steps for m in s.messages}
    assert run_ids == {result.outcome.run_id}


def test_nothing_is_rechecked_when_no_required_skill_is_weak() -> None:
    the_posting = posting(("python", "required"), ("git", "nice_to_have"))
    skills = [BOTH_MATCHED[0], {"skill_id": "git", "group": "to_strengthen", "evidence_id": "e1"}]
    result, _ = run([PYTHON, GIT_HINT], the_posting, [explained(skills)])
    assert [s.step_id for s in result.outcome.steps] == ["explain"]
    assert result.rechecked == []


def test_the_narrower_skill_is_rechecked_for_the_broader_requirement() -> None:
    postgres = MatchSkill(skill_id="postgresql", status="unverified", confidence="low",
                          evidence=[LIST])  # fmt: skip
    the_posting = posting(("sql", "required"))
    answer = [{"skill_id": "sql", "group": "matched"}]
    result, provider = run(
        [postgres], the_posting, [judged("postgresql"), explained(answer)],
        parents={"postgresql": {"sql"}},
    )  # fmt: skip
    recheck = result.outcome.steps[0].messages[0]
    assert recheck.context["skill_id"] == "postgresql"
    assert groups(result) == {"sql": "matched"}
    assert result.result is not None
    assert result.result["skills"][0]["via"] == "postgresql"  # type: ignore[index,call-overload]


def test_at_most_max_rechecks_skills_are_rechecked() -> None:
    ids = ["python", "java", "c", "go", "rust", "ruby", "php"]
    skills = [MatchSkill(skill_id=i, status="unverified", confidence="low", evidence=[LIST])
              for i in ids]  # fmt: skip
    the_posting = posting(*[(i, "required") for i in ids])
    answer = [{"skill_id": i, "group": "to_strengthen"} for i in ids]
    script: list[str | Exception] = [judged(i) for i in ids[:MAX_RECHECKS]]
    result, _ = run(skills, the_posting, [*script, explained(answer, "weak")])
    rechecks = [s for s in result.outcome.steps if s.step_id.startswith("recheck_")]
    assert len(rechecks) == MAX_RECHECKS == 5


def test_a_failed_recheck_keeps_the_old_values() -> None:
    the_posting = posting(("python", "required"), ("git", "required"))
    answer = [BOTH_MATCHED[0], {"skill_id": "git", "group": "to_strengthen", "evidence_id": "e1"}]
    result, _ = run(
        [PYTHON, GIT_HINT], the_posting,
        [ProviderUnavailableError("fake", "server_error"), explained(answer, "partial")],
    )  # fmt: skip
    assert result.outcome.status == "partial"
    assert result.outcome.failed_optional == ["recheck_1"]
    assert result.rechecked == []
    assert groups(result)["git"] == "to_strengthen"
    assert result.result is not None and result.result["explained_by"] == "agent"


def test_a_failed_matching_agent_gives_the_rules_result() -> None:
    the_posting = posting(("python", "required"), ("git", "required"))
    result, _ = run(
        [PYTHON, GIT_HINT], the_posting,
        [judged("git"), ProviderUnavailableError("fake", "server_error")],
    )  # fmt: skip
    assert result.outcome.status == "partial"
    assert result.outcome.failed_optional == ["explain"]
    assert result.result is not None
    assert result.result["explained_by"] == "rules"
    assert result.result["category"] == result.rules.category
    assert result.result["headline"] is None
    assert groups(result) == {"python": "matched", "git": "matched"}  # after the re-check
