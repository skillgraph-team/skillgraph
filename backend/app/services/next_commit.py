"""The user's next commit (M19.1, D-052): reads their repos, skills and saved matches, lets
the rules pick one change (app/skills/next_commit.py) and adds what the screen shows.

    view = get_next_commit(session, user)
    view.suggestion   # or None, and then
    view.reason       # why there is none

- **Matches:** only open postings that are a strong or partial match, strongest first. A
  weak match has so many gaps that closing one says little.
- **What a repo shows** comes from the evidence the last build saved, so nothing is suggested
  until the build has read the repos. A teammate's Dockerfile counts as the repo's; a README
  that only mentions Docker doesn't.
- **Left out:** skills the student's own code already shows, and those they hid or disputed.

Read-only: nothing is stored.
"""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Evidence,
    Match,
    Opportunity,
    Profile,
    Source,
    User,
    UserSkill,
    UserSkillEvidence,
)
from app.ingestion.github_repos import RepoInfo
from app.opportunities.visibility import visible
from app.services.matches import CATEGORY_ORDER, SkillName, skill_names, skill_parents
from app.services.repo_reading import repos_state
from app.services.repo_sources import repo_sources
from app.skills.code_check import CODE_TYPES
from app.skills.next_commit import PostingGaps, StudentRepo, may_change, next_commit
from app.skills.repo_finder import repo_weight
from app.skills.status_rules import INFERRED

GOOD_MATCHES = ("strong", "partial")
IN_REPO_TYPES = CODE_TYPES | {"repo_dependency"}
"""The evidence that says a repo has something, not only that its README names it."""
EXAMPLES = 3

NoSuggestion = Literal["no_repos", "repos_not_read", "no_matches", "no_good_matches", "nothing"]


class RepoRef(BaseModel):
    source_id: uuid.UUID
    name: str
    """`owner/repo`."""
    url: str


class HelpedPosting(BaseModel):
    id: uuid.UUID
    title: str


class Suggestion(BaseModel):
    change: str
    """The text's key: `tests`, `ci`, `docker`, `sql`, `rest_api` or `typescript`."""
    skill: SkillName
    """What the change shows."""
    repo: RepoRef
    helps: int
    """Good matches where it closes a gap."""
    required: int
    """Those among them that require it."""
    matches: int
    """All the good matches."""
    examples: list[HelpedPosting]
    """At most `EXAMPLES`, those that require it first."""


class NextCommitView(BaseModel):
    suggestion: Suggestion | None
    reason: NoSuggestion | None
    """Why there is none; null with a suggestion."""


def get_next_commit(session: Session, user: User, *, today: date | None = None) -> NextCommitView:
    state = repos_state(session, user.id)
    if state != "read":
        return _none("no_repos" if state == "none" else "repos_not_read")
    matches = _open_matches(session, user)
    if not matches:
        return _none("no_matches")
    good = [(match, title) for match, title in matches if match.category in GOOD_MATCHES]
    if not good:
        return _none("no_good_matches")

    sources = {str(source.id): source for source in repo_sources(session, user).values()}
    in_repo, skip = _skills(session, user)
    found = next_commit(
        _repos(session, user, sources, in_repo, today or datetime.now(UTC).date()),
        [_gaps(match) for match, _ in good],
        skip=skip,
        parents=skill_parents(session),
    )
    if found is None:
        return _none("nothing")
    source = sources[found.source_id]
    titles = {str(match.opportunity_id): title for match, title in good}
    return NextCommitView(
        suggestion=Suggestion(
            change=found.change,
            skill=SkillName(skill_id=found.skill_id, names=skill_names(session)[found.skill_id]),
            repo=RepoRef(source_id=source.id, name=source.title, url=source.details["html_url"]),
            helps=len(found.posting_ids),
            required=found.required,
            matches=len(good),
            examples=[
                HelpedPosting(id=uuid.UUID(i), title=titles[i])
                for i in found.posting_ids[:EXAMPLES]
            ],
        ),
        reason=None,
    )


def _none(reason: NoSuggestion) -> NextCommitView:
    return NextCommitView(suggestion=None, reason=reason)


def _open_matches(session: Session, user: User) -> list[tuple[Match, str]]:
    """With the posting's title, strongest first."""
    rows = session.execute(
        select(Match, Opportunity.title)
        .join(Opportunity, Opportunity.id == Match.opportunity_id)
        .where(Match.user_id == user.id, visible())
    ).all()
    return sorted(
        ((match, title) for match, title in rows),
        key=lambda r: (CATEGORY_ORDER.get(r[0].category or "", 9), -(r[0].score or 0), r[1]),
    )


def _gaps(match: Match) -> PostingGaps:
    def of(importance: str) -> frozenset[str]:
        return frozenset(g["skill_id"] for g in match.gaps if g["importance"] == importance)

    return PostingGaps(
        posting_id=str(match.opportunity_id), required=of("required"), nice=of("nice_to_have")
    )


def _skills(session: Session, user: User) -> tuple[dict[str, set[str]], set[str]]:
    """The skills each repo has (by source id), and the skills never to suggest."""
    skip = set(
        session.scalars(
            select(UserSkill.skill_id).where(
                UserSkill.user_id == user.id, UserSkill.hidden | UserSkill.disputed
            )
        )
    )
    rows = session.execute(
        select(
            UserSkill.skill_id,
            Evidence.source_id,
            Evidence.type,
            UserSkillEvidence.judgement,
        )
        .join(UserSkillEvidence, UserSkillEvidence.user_skill_id == UserSkill.id)
        .join(Evidence, Evidence.id == UserSkillEvidence.evidence_id)
        .where(
            UserSkill.user_id == user.id,
            Evidence.type.in_(IN_REPO_TYPES),
            UserSkillEvidence.reason_code != INFERRED,
        )
    )
    in_repo: dict[str, set[str]] = defaultdict(set)
    for skill_id, source_id, type_, judgement in rows:
        in_repo[str(source_id)].add(skill_id)
        if type_ in CODE_TYPES and judgement == "supports":
            skip.add(skill_id)
    return in_repo, skip


def _repos(
    session: Session,
    user: User,
    sources: dict[str, Source],
    in_repo: dict[str, set[str]],
    today: date,
) -> list[StudentRepo]:
    username = session.scalar(select(Profile.github_username).where(Profile.user_id == user.id))
    repos = []
    for source_id, source in sources.items():
        info = RepoInfo.model_validate({**source.details, "full_name": source.title})
        if may_change(info):
            repos.append(
                StudentRepo(
                    source_id=source_id,
                    language_shares=info.language_shares,
                    skills=frozenset(in_repo.get(source_id, ())),
                    owned=info.owner.lower() == (username or "").lower(),
                    weight=repo_weight(info, today=today),
                )
            )
    return repos
