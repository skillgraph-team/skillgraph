"""New-match notifications (M13.10): tell students about strong matches with new postings,
in the app and, if they chose it, in a weekly email digest.

`notify_new_matches(since, provider=None)`, run after each import (daily):
1. The postings students can see that arrived since `since`.
2. For each student with match alerts on (the default) and at least one shown skill, the
   rules compare their profile with each posting (M7.3; the agents' reading of the
   posting when there is one). Only **strong** matches go further.
3. With an LLM `provider`, the Matching Agent checks each strong candidate (at most
   `MAX_AGENT_CHECKS` a run): its answer can only lower the category, so it can veto a
   notification, never add one. Beyond the limit, or without an LLM, the rules decide.
4. One notification per student and posting (a unique pair: running again adds none).

`send_digests(settings)`, weekly: to each student who chose the digest **and** whose
address is confirmed (`may_email`, M13.9), one email listing their notifications not yet
emailed from the last 7 days, with an unsubscribe link that works without logging in.
The rest (list, unread count, mark read, preferences, unsubscribe) serves the API.
Flushes, never commits (except `send_digests`, which commits after each email).
"""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.agents.matching import background_of, matching_context, matching_runner
from app.agents.profile import load_catalogue
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import Plan, PlanStep, run_plan
from app.config import Settings
from app.db.models import ContactRequest, Notification, Opportunity, Organization, Profile, User
from app.db.values import Language
from app.email.sender import Email, send
from app.email.templates import render
from app.llm.types import Provider
from app.opportunities.visibility import visible
from app.services.account_emails import may_email
from app.services.matches import postings_for_matching, profile_for_matching, skill_parents
from app.services.matching_workflow import LIMITS
from app.services.profiles import get_or_create_profile
from app.skills.posting_match import ProfileSkill, match_posting

MAX_AGENT_CHECKS = 20
DIGEST_DAYS = 7


class InvalidUnsubscribeError(Exception):
    code = "invalid_or_expired_link"


class NotifyCounts(BaseModel):
    checked: int = 0
    strong: int = 0
    agent_checked: int = 0
    created: int = 0


class NotificationView(BaseModel):
    id: uuid.UUID
    kind: str
    """`new_match` (a posting) or `contact_request` (M14.5: an organization asks)."""
    opportunity_id: uuid.UUID | None
    title: str | None
    """The posting's title (a new match; or the posting a contact request is about)."""
    organization: str
    category: str | None
    read: bool
    created_at: datetime


class NotificationList(BaseModel):
    items: list[NotificationView]
    unread: int


class Preferences(BaseModel):
    match_alerts: bool
    weekly_digest: bool


def notify_new_matches(
    session: Session, *, since: datetime, provider: Provider | None = None
) -> NotifyCounts:
    counts = NotifyCounts()
    postings = list(
        session.scalars(select(Opportunity).where(visible(), Opportunity.created_at >= since))
    )
    if not postings:
        return counts
    readings = {p.id: p for p in postings_for_matching(session, "multi_agent")}
    postings = [p for p in postings if p.id in readings]  # the others have no requirements
    parents = skill_parents(session)
    catalogue = load_catalogue(session) if provider else None
    students = session.scalars(  # no profile row yet: the defaults, alerts on
        select(User)
        .outerjoin(Profile, Profile.user_id == User.id)
        .where(Profile.match_alerts.is_(True) | Profile.id.is_(None))
    )
    for student in list(students):
        skills = profile_for_matching(session, student)
        if not skills:
            continue
        profile = [
            ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
            for s in skills
        ]
        for posting in postings:
            counts.checked += 1
            reading = readings[posting.id]
            rules = match_posting(profile, reading.requirements, parents=parents)
            if rules.category != "strong" or _exists(session, student.id, posting.id):
                continue
            counts.strong += 1
            if provider and catalogue and counts.agent_checked < MAX_AGENT_CHECKS:
                counts.agent_checked += 1
                context = matching_context(
                    title=reading.title, text=reading.text, rules=rules,
                    requirements=reading.requirements, skills={s.skill_id: s for s in skills},
                    catalogue=catalogue, background=background_of(skills),
                )  # fmt: skip
                if _agent_category(context, provider, student) != "strong":
                    continue
            session.add(
                Notification(user_id=student.id, opportunity_id=posting.id, category="strong")
            )
            session.flush()
            counts.created += 1
    return counts


def _exists(session: Session, user_id: uuid.UUID, opportunity_id: uuid.UUID) -> bool:
    return (
        session.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id, Notification.opportunity_id == opportunity_id
            )
        )
        is not None
    )


def _agent_category(context: dict, provider: Provider, student: User) -> str:  # type: ignore[type-arg]
    budget = RunBudget(LIMITS)
    language: Language = student.preferred_language  # type: ignore[assignment]
    run = run_plan(
        Plan(
            steps=(
                PlanStep(id="check", agent="matching", task="explain_match",
                         expected_schema="match_explanation_v1", context=context, optional=True),
            )
        ),
        context={},
        language=language,
        runners={"matching": matching_runner(budget.client(provider))},
        budget=budget,
    )  # fmt: skip
    result = run.results.get("check")
    return str(result.get("category")) if result else "strong"  # a failed check: rules stand


def list_notifications(session: Session, user: User) -> NotificationList:
    rows = session.execute(
        select(Notification, Opportunity, Organization)
        .outerjoin(ContactRequest, ContactRequest.id == Notification.contact_request_id)
        .outerjoin(
            Opportunity,
            Opportunity.id
            == func.coalesce(Notification.opportunity_id, ContactRequest.opportunity_id),
        )
        .outerjoin(Organization, Organization.id == ContactRequest.organization_id)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    ).all()
    unread = session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    items = [
        NotificationView(
            id=n.id,
            kind=n.kind,
            opportunity_id=o.id if o else None,
            title=o.title if o else None,
            organization=org.name if org else (o.organization if o else ""),
            category=n.category,
            read=n.read_at is not None,
            created_at=n.created_at,
        )
        for n, o, org in rows
    ]
    return NotificationList(items=items, unread=unread or 0)


def mark_read(session: Session, user: User, ids: list[uuid.UUID] | None = None) -> None:
    query = update(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)
    )
    if ids:
        query = query.where(Notification.id.in_(ids))
    session.execute(query.values(read_at=datetime.now(UTC)))
    session.flush()


def get_preferences(session: Session, user: User) -> Preferences:
    profile = get_or_create_profile(session, user)
    return Preferences(match_alerts=profile.match_alerts, weekly_digest=profile.weekly_digest)


def set_preferences(session: Session, user: User, preferences: Preferences) -> Preferences:
    profile = get_or_create_profile(session, user)
    profile.match_alerts = preferences.match_alerts
    profile.weekly_digest = preferences.weekly_digest
    session.flush()
    return preferences


def unsubscribe(session: Session, token: str) -> None:
    profile = session.scalar(select(Profile).where(Profile.digest_token == token))
    if profile is None:
        raise InvalidUnsubscribeError
    profile.weekly_digest = False
    session.flush()


def send_digests(session: Session, settings: Settings, *, now: datetime | None = None) -> int:
    """Returns how many emails were sent. Unlike the other functions here it **commits**
    after each email: if a later one fails (SMTP down), the ones already sent stay marked
    `emailed_at` and are never sent twice."""
    now = now or datetime.now(UTC)
    sent = 0
    for profile, student in session.execute(
        select(Profile, User).join(User, User.id == Profile.user_id).where(Profile.weekly_digest)
    ).all():
        if not may_email(student, "digest"):
            continue
        rows = session.execute(
            select(Notification, Opportunity)
            .join(Opportunity, Opportunity.id == Notification.opportunity_id)
            .where(
                Notification.user_id == student.id,
                Notification.emailed_at.is_(None),
                Notification.created_at >= now - timedelta(days=DIGEST_DAYS),
            )
            .order_by(Notification.created_at)
        ).all()
        if not rows:
            continue
        profile.digest_token = profile.digest_token or secrets.token_urlsafe(32)
        search = f"{settings.app_url}/opportunities/search?q="
        items = "\n".join(
            f"- {o.title} ({o.organization}): {search}{quote(o.title)}" for _, o in rows
        )
        language: Language = student.preferred_language  # type: ignore[assignment]
        subject, text = render(
            "digest", language, items=items, link=f"{settings.app_url}/matches",
            unsubscribe=f"{settings.app_url}/unsubscribe?token={profile.digest_token}",
        )  # fmt: skip
        send(Email(to=student.email, kind="digest", subject=subject, text=text), settings)
        for notification, _ in rows:
            notification.emailed_at = now
        session.commit()
        sent += 1
    return sent
