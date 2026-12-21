"""New-match notifications (M13.10). Needs the test database; email goes to a temporary
outbox and the LLM is scripted, never the network.

A new posting asks for Python (required). ANA has Python demonstrated (a strong match),
BOB has Git only (weak).
- A strong new match creates one notification; running again adds none; a weak one none.
- Preferences: alerts off means no notification; the digest goes only to a confirmed
  address that chose it, lists each notification once, and its unsubscribe link works.
- With an LLM, the agent checks strong candidates and can veto them.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Notification, User
from app.services import notifications
from tests.api.test_profile import log_in, sign_up
from tests.db.factories import make_opportunity, make_requirement, make_skill, make_user_skill
from tests.llm.fakes import ScriptedProvider

ANA, BOB = "ana@example.com", "bob@example.com"
SINCE = datetime.now(UTC) - timedelta(days=1)


def user(session: Session, email: str) -> User:
    return session.scalars(select(User).where(User.email == email)).one()


@pytest.fixture
def setup(client: TestClient, db_session: Session) -> dict[str, Any]:
    python = make_skill(db_session, id="python", name_en="Python")
    git = make_skill(db_session, id="git", name_en="Git")
    for email in (ANA, BOB):
        sign_up(client, email)
    make_user_skill(
        db_session, user(db_session, ANA), python, status="demonstrated", confidence="high"
    )
    make_user_skill(
        db_session, user(db_session, BOB), git, status="demonstrated", confidence="high"
    )
    posting = make_opportunity(db_session, title="Python intern")
    make_requirement(db_session, posting, skill_id="python", importance="required")
    db_session.flush()
    return {"posting": posting, "python": python}


def notified(session: Session) -> list[str]:
    rows = session.execute(
        select(User.email).join(Notification, Notification.user_id == User.id)
    ).all()
    return sorted(r[0] for r in rows)


def test_a_strong_new_match_creates_one_notification(
    setup: dict[str, Any], db_session: Session
) -> None:
    counts = notifications.notify_new_matches(db_session, since=SINCE)
    assert counts.created == 1 and notified(db_session) == [ANA]
    notifications.notify_new_matches(db_session, since=SINCE)
    assert notified(db_session) == [ANA]


def test_alerts_off_means_no_notification(
    client: TestClient, setup: dict[str, Any], db_session: Session
) -> None:
    log_in(client, ANA)
    off = {"match_alerts": False, "weekly_digest": False}
    assert client.put("/notifications/preferences", json=off).status_code == 200
    notifications.notify_new_matches(db_session, since=SINCE)
    assert notified(db_session) == []


def test_postings_older_than_the_window_are_not_checked(
    setup: dict[str, Any], db_session: Session
) -> None:
    notifications.notify_new_matches(db_session, since=datetime.now(UTC) + timedelta(minutes=1))
    assert notified(db_session) == []


def agent_says(category: str) -> str:
    body = {
        "skills": [{"skill_id": "python", "group": "matched"}],
        "category": category,
        "level_fits": "unknown",
        "headline": "Your Python work fits this internship.",
        "explanation": "Matched: Python, shown in your work.",
        "next_step": "Put your Python project first.",
    }
    return json.dumps({"action": "final_answer", "answer": body})


def test_the_agent_can_veto_a_strong_candidate(setup: dict[str, Any], db_session: Session) -> None:
    vetoed = notifications.notify_new_matches(
        db_session, since=SINCE, provider=ScriptedProvider([agent_says("partial")])
    )
    assert (vetoed.agent_checked, vetoed.created) == (1, 0)
    kept = notifications.notify_new_matches(
        db_session, since=SINCE, provider=ScriptedProvider([agent_says("strong")])
    )
    assert kept.created == 1 and notified(db_session) == [ANA]


def test_the_api_lists_counts_and_marks_read(
    client: TestClient, setup: dict[str, Any], db_session: Session
) -> None:
    notifications.notify_new_matches(db_session, since=SINCE)
    log_in(client, ANA)
    body = client.get("/notifications").json()
    assert body["unread"] == 1
    [item] = body["items"]
    assert (item["title"], item["category"], item["read"]) == ("Python intern", "strong", False)
    assert client.post("/notifications/read", json={}).status_code == 204
    assert client.get("/notifications").json()["unread"] == 0


def test_preferences_and_the_digest(
    client: TestClient, setup: dict[str, Any], db_session: Session, tmp_path: Path
) -> None:
    settings = Settings(email_mode="file", email_outbox=tmp_path, app_url="https://app.example")
    notifications.notify_new_matches(db_session, since=SINCE)
    log_in(client, ANA)
    assert client.get("/notifications/preferences").json() == {
        "match_alerts": True, "weekly_digest": False,
    }  # fmt: skip
    client.put("/notifications/preferences", json={"match_alerts": True, "weekly_digest": True})

    assert notifications.send_digests(db_session, settings) == 0  # address not confirmed
    user(db_session, ANA).email_verified_at = datetime.now(UTC)
    db_session.flush()
    assert notifications.send_digests(db_session, settings) == 1
    assert notifications.send_digests(db_session, settings) == 0  # each listed once
    [email] = [json.loads(p.read_text(encoding="utf-8")) for p in tmp_path.glob("*.json")]
    assert email["kind"] == "digest" and "Python intern" in email["text"]
    token = email["text"].split("unsubscribe?token=")[1].split()[0]

    client.cookies.clear()
    assert client.post("/notifications/unsubscribe", json={"token": token}).status_code == 204
    log_in(client, ANA)
    assert client.get("/notifications/preferences").json()["weekly_digest"] is False
    bad = client.post("/notifications/unsubscribe", json={"token": "nope"})
    assert bad.status_code == 400


def test_a_failed_digest_doesnt_resend_the_ones_before_it(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit fix: `emailed_at` was committed only after the loop, so one SMTP failure
    made the next run send every earlier digest again."""
    from tests.db.factories import make_profile, make_user

    posting = make_opportunity(db_session)
    students = []
    for _ in range(2):
        student = make_user(db_session, email_verified_at=datetime.now(UTC))
        make_profile(db_session, student, weekly_digest=True)
        db_session.add(
            Notification(user_id=student.id, opportunity_id=posting.id, category="strong")
        )
        students.append(student)
    db_session.flush()
    sent: list[str] = []

    def send(email: Any, settings: Any) -> None:
        if sent:
            raise OSError("SMTP down")
        sent.append(email.to)

    monkeypatch.setattr(notifications, "send", send)
    with pytest.raises(OSError):
        notifications.send_digests(db_session, Settings())
    db_session.rollback()  # what the job does when it crashes

    emailed = {
        n.user_id: n.emailed_at
        for n in db_session.scalars(
            select(Notification).where(Notification.user_id.in_([s.id for s in students]))
        )
    }
    first = next(s for s in students if s.email == sent[0])
    assert emailed[first.id] is not None
    assert [uid for uid, at in emailed.items() if at is None] == [
        s.id for s in students if s is not first
    ]
