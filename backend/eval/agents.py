"""System C's profile half (M6: the Profile Agent, then the Evidence Agent), run on one
test profile without a database, for the M6 checkpoint (M6.6).

It does what the "build profile" workflow does for a user (app/services/build_profile_workflow.py),
with the same function, `run_profile_agents`: the rules' findings for the CV and each
repo (the same finders as the baseline), the Profile Agent on the CV, the merge, and the
Evidence Agent on what the rules don't decide (D-049). Status and confidence
then come from the app's rules (`compute`), as `save_profile` does.
The run's language is the profile's (en / fr).

`AgentSystem(provider)` is called like the baseline (`system(profile, index)`), and keeps
each profile's LLM calls, tokens, time, agent steps and ending in `runs` (a `JobRun`,
eval/jobs.py), for the operations table. A run
that fails or stops gives no skills for that profile (it scores as all missed), and is
counted in the report.

Needs a live model: `LLM_MODE=live` (or `record`) and Ollama or a Gemini key.
"""

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from app.agents.profile import SkillCatalogue, catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.types import Provider
from app.services.build_profile_workflow import (
    GOOD_ENDINGS,
    LIMITS,
    AgentSource,
    run_profile_agents,
)
from app.services.profile_save import EvidenceDraft
from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy
from eval.baseline import EVAL_DATE
from eval.jobs import JobRun
from eval.profiles import TestProfile
from eval.scoring import SystemSkill


@dataclass
class AgentSystem:
    provider: Provider
    catalogue: SkillCatalogue = field(
        default_factory=lambda: catalogue_from_taxonomy(read_taxonomy())
    )
    runs: list[JobRun] = field(default_factory=list)
    retry: RetryPolicy | None = None
    clock: Callable[[], float] = time.monotonic
    """For the run limits and the time taken (eval/quota.py: without pacing waits)."""

    def __call__(self, profile: TestProfile, index: SkillIndex) -> list[SystemSkill]:
        sources, rule_findings = _sources(profile, index)
        budget = RunBudget(LIMITS, clock=self.clock)
        started = self.clock()
        run = run_profile_agents(
            sources,
            rule_findings,
            self.catalogue,
            llm=budget.client(self.provider),
            budget=budget,
            language=profile.language,
            run_id=uuid.uuid4(),
            retry=self.retry,
        )
        self.runs.append(
            JobRun.of(profile.id, "profile", run.outcome, budget, self.clock() - started)
        )
        if run.outcome.status not in GOOD_ENDINGS:
            return []
        drafts = {d.draft_id: d for d in run.drafts}
        skills = []
        for skill_id, judged in sorted(run.links.items()):
            links = [_link(drafts[j.evidence_id], j.judgement, j.reason_code) for j in judged
                     if j.evidence_id in drafts]  # fmt: skip
            if not links:
                continue
            result = compute(links)
            skills.append(
                SystemSkill(skill_id=skill_id, status=result.status, confidence=result.confidence)
            )
        return skills


def _sources(
    profile: TestProfile, index: SkillIndex
) -> tuple[list[AgentSource], dict[uuid.UUID, list[Finding]]]:
    cv = AgentSource(id=uuid.uuid4(), kind="cv", text=profile.cv_text, language=profile.language)
    sources = [cv]
    findings = {cv.id: find_in_cv(profile.cv_text, index, cv_language=profile.language)}
    if profile.github:
        for repo in profile.github.repos:
            source = AgentSource(id=uuid.uuid4(), kind="github_repo", text="", language=None)
            sources.append(source)
            findings[source.id] = find_in_repo(
                repo, index, github_username=profile.github.username, today=EVAL_DATE
            )
    return sources, findings


def _link(draft: EvidenceDraft, judgement: str, reason_code: str) -> Link:
    return Link(
        evidence_id=draft.draft_id,
        source_id=str(draft.source_id),
        type=draft.finding.type,
        judgement=judgement,
        reason_code=reason_code,
        location=draft.finding.location,
    )
