"""Tests for the three systems' "Find internships" job in the evaluation (M9.1,
eval/ranking.py), offline: the LLM is the recorded fake of every agent
(tests/fixtures/llm/recorded_agents.py).

- Every system ranks only the profile's labeled postings, from the same rules profile.
- System A uses no LLM; B and C keep their LLM calls, tokens and agent steps.
- A failing model: B and C fall back to the rules for every posting, so the job still
  ends with a ranking (`partial`), and the failed steps are counted.
"""

from app.agents.runtime.orchestrator import RetryPolicy
from eval.profiles import load_profiles
from eval.ranking import MultiRanking, RulesRanking, SingleRanking, labeled_postings
from tests.fixtures.llm.recorded_agents import RecordedAgents

PROFILE = next(p for p in load_profiles() if p.id == "p01")
NO_RETRY = RetryPolicy(max_attempts=1)


def test_candidates_are_the_profiles_labeled_postings() -> None:
    by_profile = labeled_postings()
    assert len(by_profile) == len(load_profiles())
    assert all(3 <= len(ids) <= 4 for ids in by_profile.values())
    assert by_profile["p01"][:2] == ["o01", "o31"]  # in the labels' order


def test_rules_rank_the_labeled_postings_without_an_llm() -> None:
    ranking = RulesRanking()(PROFILE)
    assert set(ranking.posting_ids) <= set(labeled_postings()["p01"])
    assert len(ranking.posting_ids) == 3
    assert all(c in ("strong", "partial", "weak") for c in ranking.categories)
    job = ranking.job
    assert job.status == "succeeded" and job.llm_calls == 0 and job.agent_steps == 0
    assert job.postings_matched == 3


def test_multi_agent_ranks_with_its_agents_and_keeps_their_cost() -> None:
    ranking = MultiRanking(RecordedAgents("en"))(PROFILE)
    assert len(ranking.posting_ids) == 3
    assert set(ranking.posting_ids) <= set(labeled_postings()["p01"])
    job = ranking.job
    assert job.job == "matching" and job.status in ("succeeded", "partial")
    assert job.llm_calls > 3 and job.tokens_in == 100 * job.llm_calls
    assert job.agent_steps >= 3 + 3  # at least one reading and one explanation per match
    assert job.failed_steps == 0


def test_single_agent_makes_one_call_per_posting() -> None:
    ranking = SingleRanking(RecordedAgents("en"))(PROFILE)
    assert len(ranking.posting_ids) == 3
    assert ranking.job.llm_calls == 3 and ranking.job.agent_steps == 3


def test_a_failing_model_falls_back_to_the_rules_and_counts_the_failures() -> None:
    rules = RulesRanking()(PROFILE)
    tasks = ["extract_requirements", "judge_skill", "explain_match", "suggest_next_steps",
             "find_internship_match"]  # fmt: skip
    for system in (
        MultiRanking(RecordedAgents("en", fail_tasks=tasks), retry=NO_RETRY),
        SingleRanking(RecordedAgents("en", fail_tasks=tasks), retry=NO_RETRY),
    ):
        ranking = system(PROFILE)
        assert ranking.job.status == "partial"
        assert ranking.job.failed_steps == ranking.job.agent_steps > 0
        assert ranking.posting_ids == rules.posting_ids
