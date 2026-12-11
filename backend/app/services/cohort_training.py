"""Training suggestions for a cohort (M15.4): cohort analytics (M15.3) → the Training
Agent (app/agents/training.py).

`suggest(user, org_id, cohort_id, posting_ids, language, provider)`, step by step:
1. `cohort_analytics.analytics` computes the protected figures (same checks, audited
   `cohort_viewed`). A withheld group gets no suggestions.
2. Gaps across the chosen postings, per skill: students missing it and with it to
   strengthen (a student's gap for a skill doesn't depend on the posting, so the first
   posting's figures stand; hidden stays hidden), and how many postings ask for it.
   Skills with no visible figure are left out; most frequent first.
3. **Only these aggregates** go to the agent (`training_context`); the agent never sees
   a profile. A failed agent step falls back to `rules_training` (figures and
   resources, no sentences).
Reads only, plus the audit entry. Flushes but never commits.
"""

import uuid
from collections.abc import Sequence

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.runtime.limits import RunBudget, RunLimits
from app.agents.runtime.orchestrator import Plan, PlanStep, run_plan
from app.agents.training import (
    FinalSuggestion,
    GapFigures,
    rules_training,
    training_context,
    training_runner,
)
from app.db.models import User
from app.db.values import Language
from app.llm.types import Provider
from app.services.cohort_analytics import analytics
from app.skills.resources import read_resources

LIMITS = RunLimits(max_llm_calls=4, max_tokens=40_000, max_seconds=120)


class TrainingResult(BaseModel):
    withheld: bool
    students: int | None
    suggestions: list[FinalSuggestion]
    explained_by: str
    """`agent` when the agent's run succeeded (some suggestions may still be the rules'
    after a failed check: see each `written_by`), `rules` when it failed."""


def suggest(
    session: Session,
    user: User,
    org_id: uuid.UUID,
    cohort_id: uuid.UUID | None,
    posting_ids: Sequence[uuid.UUID],
    *,
    language: Language,
    provider: Provider,
) -> TrainingResult:
    figures = analytics(session, user, org_id, cohort_id, posting_ids)
    if figures.withheld:
        return TrainingResult(withheld=True, students=None, suggestions=[], explained_by="rules")
    gaps: dict[str, GapFigures] = {}
    for posting in figures.gaps:
        for row in posting.skills:
            if row.missing is None and row.to_strengthen is None:
                continue
            if row.skill_id in gaps:
                gaps[row.skill_id].postings_asking += 1
            else:
                gaps[row.skill_id] = GapFigures(
                    skill_id=row.skill_id, name=row.names.get(language) or row.names["en"],
                    missing=row.missing, to_strengthen=row.to_strengthen, postings_asking=1,
                )  # fmt: skip
    ordered = sorted(
        gaps.values(),
        key=lambda g: (
            -((g.missing or 0) + (g.to_strengthen or 0)),
            -g.postings_asking,
            g.skill_id,
        ),
    )
    resources = read_resources()
    context = training_context(
        figures.students, [p.title for p in figures.gaps], ordered,
        language=language, resources=resources,
    )  # fmt: skip
    budget = RunBudget(LIMITS)
    run = run_plan(
        Plan(
            steps=(
                PlanStep(
                    id="training",
                    agent="training",
                    task="suggest_training",
                    expected_schema="training_suggestions_v1",
                    context=context,
                    optional=True,  # a failed run falls back to the rules
                ),
            )
        ),
        context={},
        language=language,
        runners={"training": training_runner(budget.client(provider), resources)},
        budget=budget,
    )
    result = run.results.get("training")
    if result is None:
        return TrainingResult(
            withheld=False, students=figures.students, explained_by="rules",
            suggestions=rules_training(context, resources, language=language),
        )  # fmt: skip
    raw = result.get("suggestions")
    suggestions = [FinalSuggestion.model_validate(s) for s in raw] if isinstance(raw, list) else []
    return TrainingResult(
        withheld=False, students=figures.students, suggestions=suggestions, explained_by="agent"
    )
