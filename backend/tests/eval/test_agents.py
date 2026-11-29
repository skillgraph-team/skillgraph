"""Tests for System C's profile half in the evaluation (M6.6, eval/agents.py), offline: the
LLM is the workflow tests' recorded fake, which judges evidence exactly like the rules.

- With a model that judges like the rules and finds nothing new, the agents give the
  baseline's answer for a test profile: the plumbing (sources, merge, drafts, status
  rules) adds nothing of its own.
- Each run's LLM calls and tokens are kept for the cost table.
- A run that fails gives no skills, and is recorded as failed.
"""

from app.skills.index import SkillIndex
from eval.agents import AgentSystem
from eval.baseline import run_baseline
from eval.profiles import load_profiles
from tests.services.test_build_profile_workflow import RecordedLLM

PROFILE = next(p for p in load_profiles() if p.id == "p05")


def test_a_model_that_judges_like_the_rules_gives_the_baselines_answer() -> None:
    system = AgentSystem(RecordedLLM())
    index = SkillIndex.from_csv()
    assert system(PROFILE, index) == run_baseline(PROFILE, index)
    [run] = system.runs
    assert run.profile_id == "p05" and run.status == "succeeded"
    assert run.llm_calls > 1 and run.tokens_in == 100 * run.llm_calls


def test_a_failed_run_gives_no_skills_and_is_recorded() -> None:
    system = AgentSystem(RecordedLLM(judging_fails=True))
    assert system(PROFILE, SkillIndex.from_csv()) == []
    assert system.runs[0].status == "failed"
