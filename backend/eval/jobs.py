"""What one system's run on one profile cost, and how it ended (M9.1): the operations half
of the evaluation table (completion rate, time, cost, failure rate, coordination overhead).

A **job** is one workflow run for one test profile: `profile` (build the skill profile:
System A's rules or System C's Profile and Evidence Agents) or `matching` (the "Find
internships" job: rank the profile's postings, eval/ranking.py). Each `JobRun` keeps its
ending, LLM calls, tokens, seconds and agent steps; `JobRun.of` reads them from the run's
`PlanResult` and its budget. System A's jobs use no agent: 0 calls, 0 steps.

`operations(jobs)` sums them:
- **Completion rate**: the share of jobs that ended with a result (`succeeded`, or
  `partial`: an optional step failed and the rules filled in).
- **Failure rate**: the share of agent steps that failed after their retries (an optional
  one then falls back to the rules). `None` with no agent steps (System A).
- **Time and cost**: seconds, LLM calls, tokens in and out; money is $0 (D-034).
- **Coordination overhead** (matching jobs only): agent steps, LLM calls, tokens and
  seconds per matched posting. System B makes one step per posting by design (D-037), so
  System C's overhead is its numbers minus B's.
"""

from dataclasses import asdict, dataclass
from typing import Any, Literal

from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import PlanResult

Job = Literal["profile", "matching"]
COMPLETED = ("succeeded", "partial")


@dataclass(frozen=True)
class JobRun:
    profile_id: str
    job: Job
    status: str
    """`succeeded`, `partial`, `failed` or `stopped` (a run limit was reached)."""
    llm_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    agent_steps: int = 0
    failed_steps: int = 0
    postings_matched: int = 0

    @classmethod
    def of(
        cls,
        profile_id: str,
        job: Job,
        outcome: PlanResult,
        budget: RunBudget,
        seconds: float,
        postings_matched: int = 0,
    ) -> "JobRun":
        used = budget.used
        return cls(
            profile_id=profile_id,
            job=job,
            status=outcome.status,
            llm_calls=used.llm_calls,
            tokens_in=used.tokens_in,
            tokens_out=used.tokens_out,
            seconds=round(seconds, 1),
            agent_steps=sum(s.status in ("succeeded", "failed") for s in outcome.steps),
            failed_steps=sum(s.status == "failed" for s in outcome.steps),
            postings_matched=postings_matched,
        )

    @property
    def completed(self) -> bool:
        return self.status in COMPLETED


def operations(jobs: list[JobRun], *, details: bool = True) -> dict[str, Any]:
    """The operations numbers of a system's jobs (see the module docstring). `details`:
    also every job (left out for real profiles, D-013)."""
    steps = sum(j.agent_steps for j in jobs)
    seconds = sum(j.seconds for j in jobs)
    profiles = len({j.profile_id for j in jobs})
    matching = [j for j in jobs if j.job == "matching"]
    postings = sum(j.postings_matched for j in matching)
    out: dict[str, Any] = {
        "jobs_run": len(jobs),
        "jobs_completed": sum(j.completed for j in jobs),
        "completion_rate": sum(j.completed for j in jobs) / len(jobs) if jobs else None,
        "agent_steps": steps,
        "failed_steps": sum(j.failed_steps for j in jobs),
        "failure_rate": sum(j.failed_steps for j in jobs) / steps if steps else None,
        "not_completed": [f"{j.profile_id} {j.job}: {j.status}" for j in jobs if not j.completed],
        "usd": 0.0,
        "seconds_total": round(seconds, 1),
        "seconds_per_profile": round(seconds / profiles, 1) if profiles else 0.0,
        "llm_calls": sum(j.llm_calls for j in jobs),
        "tokens_in": sum(j.tokens_in for j in jobs),
        "tokens_out": sum(j.tokens_out for j in jobs),
        "by_job": {
            kind: _job_totals([j for j in jobs if j.job == kind])
            for kind in ("profile", "matching")
            if any(j.job == kind for j in jobs)
        },
        "coordination": {
            "postings_matched": postings,
            "agent_steps_per_posting": _per(sum(j.agent_steps for j in matching), postings),
            "llm_calls_per_posting": _per(sum(j.llm_calls for j in matching), postings),
            "tokens_per_posting": _per(sum(j.tokens_in + j.tokens_out for j in matching), postings),
            "seconds_per_posting": _per(sum(j.seconds for j in matching), postings),
        },
    }
    if details:
        out["jobs"] = [asdict(j) for j in jobs]
    return out


def _job_totals(jobs: list[JobRun]) -> dict[str, Any]:
    return {
        "runs": len(jobs),
        "completed": sum(j.completed for j in jobs),
        "seconds_per_run": _per(sum(j.seconds for j in jobs), len(jobs)),
        "llm_calls_per_run": _per(sum(j.llm_calls for j in jobs), len(jobs)),
        "tokens_per_run": _per(sum(j.tokens_in + j.tokens_out for j in jobs), len(jobs)),
    }


def _per(amount: float, count: int) -> float | None:
    return round(amount / count, 1) if count else None
