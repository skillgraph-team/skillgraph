"""The three systems' "Find internships" job on one test profile, without a database (M9.1).
What the evaluation scores with precision@k (eval/scoring.py).

    ranking = MultiRanking(provider)(profile)
    ranking.posting_ids   # the profile's postings, best first (at most MAX_MATCHES)
    ranking.categories    # the system's category for each
    ranking.job           # its ending, LLM calls, tokens, steps (eval/jobs.py)

**Same inputs for every system (D-038):**
- The profile is System A's (the rules, with each skill's evidence: `match_skills`, as
  eval/match.py), so the numbers compare the matching job alone.
- The postings are the profile's **labeled** ones (3 or 4, relevance.json), each with the
  rules' requirements (`find_requirements`): only labeled pairs can be scored, and the
  57 labels cover 57 of the 561 profile × posting pairs.

**The systems** (each the app's own function):
- `RulesRanking` (System A): `rank_postings`, the rules' order (category, then score).
- `SingleRanking` (System B): `find_internships_single` (one agent call per posting, M8.5).
- `MultiRanking` (System C): `find_internships` (Opportunity Agent reads, Evidence
  re-check, Matching Agent, Development Agent, M8.3).
B and C rank by their report's order: the agents' category, then the rules' score. Each
run has its own budget (`LIMITS`) and the profile's language (en / fr). A run that
stops on a limit gives no ranking: its profile scores as all missed.
"""

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache

from app.agents.matching import MatchSkill
from app.agents.profile import SkillCatalogue, catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.types import Provider
from app.services.find_internships_workflow import (
    LIMITS,
    MAX_MATCHES,
    InternshipReport,
    PostingCandidate,
    find_internships,
    rank_postings,
)
from app.services.single_agent_workflow import find_internships_single
from app.skills.index import SkillIndex
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import ProfileSkill, match_posting, parents_of
from app.skills.taxonomy import read_taxonomy
from eval.jobs import JobRun
from eval.match import match_skills
from eval.opportunities import load_postings, load_relevance
from eval.profiles import TestProfile


@dataclass(frozen=True)
class Ranking:
    profile_id: str
    posting_ids: list[str]
    categories: list[str]
    job: JobRun


@cache
def labeled_postings() -> dict[str, list[str]]:
    """Each profile's labeled posting ids, in the labels' order."""
    out: dict[str, list[str]] = {}
    for label in load_relevance():
        out.setdefault(label.profile_id, []).append(label.posting_id)
    return out


def posting_uuid(posting_id: str) -> uuid.UUID:
    """A fixed id for a test posting (`o01`), so a report's matches map back to it."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"skillgraph-eval:{posting_id}")


@dataclass
class _Inputs:
    """What every system starts from: the skill list, the taxonomy, the postings."""

    index: SkillIndex = field(default_factory=SkillIndex.from_csv)

    def __post_init__(self) -> None:
        taxonomy = read_taxonomy()
        self.parents = parents_of((r.child_id, r.parent_id) for r in taxonomy.relations)
        self.catalogue: SkillCatalogue = catalogue_from_taxonomy(taxonomy)
        self.postings = {p.id: p for p in load_postings()}
        self.ids = {posting_uuid(i): i for i in self.postings}

    def of(self, profile: TestProfile) -> tuple[list[MatchSkill], list[PostingCandidate]]:
        skills = match_skills(profile, self.index)
        candidates = []
        for posting_id in labeled_postings()[profile.id]:
            p = self.postings[posting_id]
            candidates.append(
                PostingCandidate(
                    id=posting_uuid(posting_id),
                    title=p.title,
                    text=p.description,
                    requirements=find_requirements(p.description, self.index),
                    read_by_agent=False,
                )
            )
        return skills, candidates

    def ranking(
        self, profile: TestProfile, report: InternshipReport | None, job: JobRun
    ) -> Ranking:
        matches = report.matches if report else []
        return Ranking(
            profile_id=profile.id,
            posting_ids=[self.ids[uuid.UUID(m.opportunity_id)] for m in matches],
            categories=[m.category for m in matches],
            job=job,
        )


class RulesRanking:
    """System A: the rules rank the postings; the best `MAX_MATCHES` are its report."""

    def __init__(self) -> None:
        self.inputs = _Inputs()

    def __call__(self, profile: TestProfile) -> Ranking:
        started = time.monotonic()
        skills, candidates = self.inputs.of(profile)
        rules_profile = [
            ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
            for s in skills
        ]
        best = rank_postings(candidates, rules_profile, self.inputs.parents)[:MAX_MATCHES]
        categories = [
            str(match_posting(rules_profile, p.requirements, parents=self.inputs.parents).category)
            for p in best
        ]
        job = JobRun(
            profile_id=profile.id,
            job="matching",
            status="succeeded",
            seconds=round(time.monotonic() - started, 1),
            postings_matched=len(best),
        )
        return Ranking(
            profile_id=profile.id,
            posting_ids=[self.inputs.ids[p.id] for p in best],
            categories=categories,
            job=job,
        )


class _AgentRanking:
    def __init__(
        self,
        provider: Provider,
        retry: RetryPolicy | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.provider = provider
        self.retry = retry
        self.clock = clock  # the run limits and time taken (eval/quota.py)
        self.inputs = _Inputs()


class MultiRanking(_AgentRanking):
    """System C: the "Find internships" workflow of M8.3."""

    def __call__(self, profile: TestProfile) -> Ranking:
        skills, candidates = self.inputs.of(profile)
        budget = RunBudget(LIMITS, clock=self.clock)
        started = self.clock()
        run = find_internships(
            skills,
            candidates,
            parents=self.inputs.parents,
            catalogue=self.inputs.catalogue,
            llm=budget.client(self.provider),
            budget=budget,
            language=profile.language,
            run_id=uuid.uuid4(),
            retry=self.retry,
        )
        matched = len(run.report.matches) if run.report else 0
        job = JobRun.of(
            profile.id, "matching", run.outcome, budget, self.clock() - started, matched
        )
        return self.inputs.ranking(profile, run.report, job)


class SingleRanking(_AgentRanking):
    """System B: the same job done by one agent (M8.5)."""

    def __call__(self, profile: TestProfile) -> Ranking:
        skills, candidates = self.inputs.of(profile)
        budget = RunBudget(LIMITS, clock=self.clock)
        started = self.clock()
        run = find_internships_single(
            skills,
            candidates,
            parents=self.inputs.parents,
            catalogue=self.inputs.catalogue,
            llm=budget.client(self.provider),
            budget=budget,
            language=profile.language,
            run_id=uuid.uuid4(),
            retry=self.retry,
        )
        matched = len(run.report.matches) if run.report else 0
        job = JobRun.of(
            profile.id, "matching", run.outcome, budget, self.clock() - started, matched
        )
        return self.inputs.ranking(profile, run.report, job)
