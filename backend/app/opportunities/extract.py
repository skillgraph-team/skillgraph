"""Extracts every posting's requirements and saves them (M7.2).

    cd backend && uv run python -m app.opportunities.extract --system rules
    cd backend && uv run python -m app.opportunities.extract --system agent [--only ollama]

Run it after loading the postings (`python -m app.opportunities.seed`), and again after
a posting's text changed (the seed then deletes its old requirements).

- `rules` (System A): `find_requirements` (app/skills/posting_finder.py) on each posting.
  Instant, no LLM.
- `agent` (System C): the Opportunity Agent (app/agents/opportunity.py), one run per
  posting, through the orchestrator so a bad answer or an unavailable model is retried
  (M5.3), with the default run limits. The language of the run is the posting's
  language. A posting whose run fails keeps its previous agent requirements, and is
  listed in the output.

Both save through `save_requirements` (app/services/opportunity_requirements.py), each
system into its own rows. `extract_with_rules` / `extract_with_agent` flush but never
commit; the command commits.
"""

import argparse
import uuid
from typing import cast

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.opportunity import opportunity_context, opportunity_runner
from app.agents.profile import SkillCatalogue, load_catalogue
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import Plan, PlanStep, RetryPolicy, run_plan
from app.db.models import Opportunity
from app.db.values import Language
from app.llm.types import Provider
from app.opportunities.requirements import PostingRequirements
from app.services.opportunity_requirements import save_requirements
from app.skills.index import SkillIndex, load_index
from app.skills.posting_finder import find_requirements


class ExtractCounts(BaseModel):
    postings: int
    rows: int
    failed: list[uuid.UUID]
    """Postings whose agent run failed (rules never fail)."""


def extract_with_rules(session: Session, index: SkillIndex) -> ExtractCounts:
    rows = 0
    postings = _postings(session)
    for posting in postings:
        found = find_requirements(posting.description, index)
        rows += save_requirements(session, posting.id, found, produced_by="rules")
    return ExtractCounts(postings=len(postings), rows=rows, failed=[])


def extract_with_agent(
    session: Session,
    provider: Provider,
    catalogue: SkillCatalogue,
    *,
    retry: RetryPolicy | None = None,
) -> ExtractCounts:
    rows = 0
    failed: list[uuid.UUID] = []
    postings = _postings(session)
    for posting in postings:
        found = agent_requirements(
            posting.description, posting.language, provider, catalogue, retry=retry
        )
        if found is None:
            failed.append(posting.id)
            continue
        rows += save_requirements(session, posting.id, found, produced_by="multi_agent")
    return ExtractCounts(postings=len(postings), rows=rows, failed=failed)


def agent_requirements(
    text: str,
    language: str,
    provider: Provider,
    catalogue: SkillCatalogue,
    *,
    retry: RetryPolicy | None = None,
) -> PostingRequirements | None:
    """The Opportunity Agent's checked answer for one posting, or None if the run failed."""
    budget = RunBudget()
    result = run_plan(
        Plan(
            steps=(
                PlanStep(
                    id="requirements",
                    agent="opportunity",
                    task="extract_requirements",
                    expected_schema="posting_requirements_v1",
                    context=opportunity_context(text, catalogue),
                ),
            )
        ),
        context={},
        language=cast(Language, language),
        runners={"opportunity": opportunity_runner(budget.client(provider), catalogue)},
        budget=budget,
        retry=retry,
    )
    answer = result.results.get("requirements")
    if result.status != "succeeded" or answer is None:
        return None
    return PostingRequirements.model_validate(answer["requirements"])


def _postings(session: Session) -> list[Opportunity]:
    """Approved postings only (M13.3): pending ones are read when a platform admin approves
    them, rejected and withdrawn ones never."""
    query = select(Opportunity).where(Opportunity.status == "approved")
    return list(session.scalars(query.order_by(Opportunity.title)))


def main() -> None:
    from app.config import get_settings
    from app.db.session import SessionLocal
    from app.llm.factory import build_provider

    parser = argparse.ArgumentParser(prog="python -m app.opportunities.extract")
    parser.add_argument("--system", choices=["rules", "agent"], required=True)
    parser.add_argument("--only", choices=["gemini", "ollama"], help="one LLM provider")
    args = parser.parse_args()
    with SessionLocal() as session:
        if args.system == "rules":
            counts = extract_with_rules(session, load_index(session))
        else:
            provider = build_provider(get_settings(), only=args.only)
            counts = extract_with_agent(session, provider, load_catalogue(session))
        session.commit()
    print(f"Requirements ({args.system}): {counts.rows} saved for {counts.postings} postings")
    if counts.failed:
        print(f"Failed (kept their previous requirements): {[str(i) for i in counts.failed]}")


if __name__ == "__main__":
    main()
