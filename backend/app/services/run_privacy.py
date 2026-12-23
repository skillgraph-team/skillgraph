"""Removes what the agents' runs kept of a user's GitHub data (M18.4): when they withdraw
their consent, remove a repo, or import another username.

    forget_runs(session, user, since=github_data_since(profile, user))

An agent run quotes the evidence it read: in its messages, in the report of "Find
internships", in the sentences of the matches and in the explanations of judged evidence.
The agents rewrite what they read, so no search could find every trace of a repo. So we
don't search: **every run of the user that ended after they allowed GitHub** is emptied
(`since`: nothing earlier can hold GitHub data). Whole runs from before stay as they were.

- Messages keep who, what, when, status, tokens and error codes, which is all the run page
  shows; `context`, `result` and the error's note are emptied. The envelope stays valid.
- The report keeps its counts and loses its matches. The results of the other workflows
  are only skill ids and codes: they stay (the weekly re-sync needs them).
- The matches those runs explained are replaced by the rules' matches.
- The explanations of the evidence that's left are removed: the reason codes stay.
- A run still going is marked, and what it saves from then on is emptied or not saved
  (`run_log.content_removed`).

Run it after the sources are deleted and the skills recomputed. Flushes, never commits.
Deleting the account needs none of this: the runs are deleted with it.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.db.models import (
    AgentMessage,
    AgentRun,
    Match,
    User,
    UserSkill,
    UserSkillEvidence,
)
from app.services.matches import match_all_with_rules
from app.services.run_log import CONTENT_REMOVED, without_content

_RESULTS_WITHOUT_QUOTES = ("build_profile", "match_opportunity")


def forget_runs(session: Session, user: User, *, since: datetime) -> None:
    session.flush()
    # Locked: a run that is saving a step finishes that first, so we see it below.
    runs = session.scalars(
        select(AgentRun)
        .where(
            AgentRun.user_id == user.id,
            or_(AgentRun.finished_at.is_(None), AgentRun.finished_at >= since),
        )
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).all()
    for run in runs:
        if run.status == "running":
            run.stop_reason = CONTENT_REMOVED
        if run.result is not None and run.workflow not in _RESULTS_WITHOUT_QUOTES:
            run.result = {**run.result, "matches": []}
        messages = session.execute(
            select(AgentMessage.id, AgentMessage.envelope).where(AgentMessage.run_id == run.id)
        ).all()
        if messages:
            session.execute(
                update(AgentMessage),
                [{"id": m.id, "envelope": without_content(m.envelope)} for m in messages],
            )
    session.flush()
    ids = [run.id for run in runs]
    if ids:
        _forget_explanations(session, user, ids)


def _forget_explanations(session: Session, user: User, run_ids: Sequence[uuid.UUID]) -> None:
    session.execute(
        update(UserSkillEvidence)
        .where(
            UserSkillEvidence.user_skill_id.in_(
                select(UserSkill.id).where(UserSkill.user_id == user.id)
            ),
            UserSkillEvidence.explanation.is_not(None),
        )
        .values(explanation=None)
        .execution_options(synchronize_session="fetch")
    )
    deleted = session.scalars(
        delete(Match)
        .where(Match.user_id == user.id, Match.agent_run_id.in_(run_ids))
        .returning(Match.id)
        .execution_options(synchronize_session="fetch")
    ).all()
    if deleted:
        match_all_with_rules(session, user)
