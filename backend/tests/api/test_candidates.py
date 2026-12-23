"""Candidate search for employers (M14.3, D-025, docs/design/sharing.md). Needs the test
database.

Skill list: postgresql → sql; python. Students (made with factories):
- ANA shares `skills_with_evidence`: python demonstrated (repo code + CV list: high),
  postgresql claimed (CV list);
- BOB shares `skills`: python claimed (CV list);
- CAM is hidden: python demonstrated;
- DIA shares `skills`, but disputed her python skill.
They all agreed to the present sharing text (`agree`), whatever today's date is.
"""

from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEntry, Organization, Profile, Skill, SkillRelation, User
from app.services import candidates
from app.services.sharing import SHARING_TEXT_DATE, set_sharing
from tests.api.test_profile import error_code, log_in, sign_up
from tests.db.factories import make_evidence, make_link, make_skill, make_source, make_user_skill

EMPLOYER, OUTSIDER = "employer@example.com", "outsider@example.com"
ANA, BOB, CAM, DIA = (f"{n}@example.com" for n in ("ana", "bob", "cam", "dia"))


def user(session: Session, email: str) -> User:
    return session.scalars(select(User).where(User.email == email)).one()


def give(session: Session, student: User, skill_id: str, types: list[str], **flags: Any) -> None:
    """A skill with one evidence piece per type, each from its own source. `flags` set the
    stored status and confidence (as a profile build would) and corrections."""
    us = make_user_skill(session, student, session.get_one(Skill, skill_id), **flags)
    for n, kind in enumerate(types):
        source = make_source(session, student, kind="cv", title=f"s{n}")
        evidence = make_evidence(
            session, student, source, type=kind, quote=f"secret quote {skill_id}"
        )
        reason = "concrete_work" if kind.startswith("repo") else "named_in_list"
        make_link(session, us, evidence, reason_code=reason)


def agree(session: Session, student: User, level: Any, *, at: datetime = SHARING_TEXT_DATE) -> None:
    """Shares at `level`, having agreed at `at` (by default, to the present text)."""
    set_sharing(session, student, level, consent=True)
    profile = session.scalars(select(Profile).where(Profile.user_id == student.id)).one()
    profile.sharing_consent_at = at
    session.flush()


OLD_TEXT = SHARING_TEXT_DATE - timedelta(seconds=1)


@pytest.fixture
def org(client: TestClient, db_session: Session) -> dict[str, Any]:
    for skill_id in ("python", "postgresql", "sql"):
        make_skill(db_session, id=skill_id, name_en=skill_id.title())
    db_session.add(SkillRelation(child_id="postgresql", parent_id="sql"))
    for email in (ANA, BOB, CAM, DIA, OUTSIDER):
        sign_up(client, email)
    ana, bob, cam, dia = (user(db_session, e) for e in (ANA, BOB, CAM, DIA))
    give(
        db_session,
        ana,
        "python",
        ["repo_code", "cv_skills_list"],
        status="demonstrated",
        confidence="high",
    )
    give(db_session, ana, "postgresql", ["cv_skills_list"])
    give(db_session, bob, "python", ["cv_skills_list"])
    give(db_session, cam, "python", ["repo_code"], status="demonstrated")
    give(db_session, dia, "python", ["repo_code"], status="demonstrated", disputed=True)
    agree(db_session, ana, "skills_with_evidence")
    agree(db_session, bob, "skills")
    agree(db_session, dia, "skills")
    sign_up(client, EMPLOYER)
    body: dict[str, Any] = client.post(
        "/organizations", json={"name": "Acme", "kind": "employer"}
    ).json()
    organization = db_session.get_one(Organization, body["id"])
    organization.verified_at = organization.created_at
    db_session.flush()
    return body


def search(client: TestClient, org: dict[str, Any], **params: Any):  # type: ignore[no-untyped-def]
    return client.get(f"/organizations/{org['id']}/candidates", params=params)


def test_only_members_of_a_verified_employer_search(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    log_in(client, OUTSIDER)
    assert search(client, org, skill="python").status_code == 404
    log_in(client, EMPLOYER)
    db_session.get_one(Organization, org["id"]).verified_at = None
    db_session.flush()
    response = search(client, org, skill="python")
    assert response.status_code == 403 and error_code(response) == "not_allowed"


def test_hidden_and_disputed_never_appear_and_ranking_follows_evidence(
    client: TestClient, org: dict[str, Any]
) -> None:
    found = search(client, org, skill="python").json()
    assert [c["level"] for c in found] == ["skills_with_evidence", "skills"]  # ANA, then BOB
    assert [c["skills"][0]["status"] for c in found] == ["demonstrated", "claimed"]


def test_cards_respect_the_level_and_never_identify_the_student(
    client: TestClient, org: dict[str, Any]
) -> None:
    ana, bob = search(client, org, skill="python").json()
    text = str([ana, bob])
    for secret in ("ana@", "bob@", "secret quote", "s0", "s1"):
        assert secret not in text
    python = next(s for s in ana["skills"] if s["skill_id"] == "python")
    assert {e["kind"] for e in python["evidence"]} == {"github_repo", "cv"}
    # Not `code_check` (M18.5): for the student only.
    assert set(python) == {
        "skill_id", "names", "status", "confidence", "self_described", "evidence"
    }  # fmt: skip
    assert set(python["evidence"][0]) == {"kind", "month", "reason_code"}
    assert all(s["evidence"] == [] for s in bob["skills"])
    assert ana["code"].startswith("C-") and ana["code"] != bob["code"]


def python_of(card: dict[str, Any]) -> tuple[str, bool | None]:
    [python] = [s for s in card["skills"] if s["skill_id"] == "python"]
    return python["status"], python["self_described"]


def test_a_skill_only_the_candidate_describes_says_so(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    """D-051: in the search and on the card; the status and the filter don't change."""
    cam = user(db_session, CAM)  # python from code
    agree(db_session, cam, "skills")
    sign_up(client, "eve@example.com")
    eve = user(db_session, "eve@example.com")
    give(db_session, eve, "python", ["cv_project", "manual_project"], status="demonstrated")
    agree(db_session, eve, "skills")
    log_in(client, EMPLOYER)

    found = search(client, org, skill="python", min_status="demonstrated").json()
    assert sorted(python_of(c) for c in found) == [
        ("demonstrated", False), ("demonstrated", False), ("demonstrated", True)
    ]  # fmt: skip
    [described] = [c for c in found if python_of(c)[1]]
    opened = client.get(f"/organizations/{org['id']}/candidates/{described['code']}").json()
    assert python_of(opened) == ("demonstrated", True)


@pytest.mark.parametrize("level", ["skills", "skills_with_evidence"])
def test_an_older_consent_doesnt_share_who_describes_a_skill(
    client: TestClient, org: dict[str, Any], db_session: Session, level: str
) -> None:
    """The student stays visible as before, with the status and no word about its basis."""
    ana, bob = user(db_session, ANA), user(db_session, BOB)
    agree(db_session, ana, level, at=OLD_TEXT)
    agree(db_session, bob, level, at=OLD_TEXT)

    found = search(client, org, skill="python").json()
    assert [(c["level"], python_of(c)) for c in found] == [
        (level, ("demonstrated", None)), (level, ("claimed", None))
    ]  # fmt: skip
    for listed in found:
        opened = client.get(f"/organizations/{org['id']}/candidates/{listed['code']}").json()
        assert {s["self_described"] for s in opened["skills"]} == {None}

    agree(db_session, bob, level)  # agreeing again is enough
    assert python_of(search(client, org, skill="python").json()[1]) == ("claimed", True)


def test_minimum_status_confidence_and_the_skill_list_hierarchy(
    client: TestClient, org: dict[str, Any]
) -> None:
    assert len(search(client, org, skill="python", min_status="demonstrated").json()) == 1
    assert len(search(client, org, skill="python", min_confidence="high").json()) == 1
    by_group = search(client, org, skill="sql").json()  # ANA's PostgreSQL is SQL
    assert len(by_group) == 1 and by_group[0]["level"] == "skills_with_evidence"
    assert search(client, org, skill=["python", "sql"]).json()[0]["code"] == by_group[0]["code"]
    assert search(client, org).status_code == 422  # at least one skill


def test_codes_are_stable_per_organization_and_open_a_card(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    first = search(client, org, skill="python").json()[0]["code"]
    assert search(client, org, skill="python").json()[0]["code"] == first
    card = client.get(f"/organizations/{org['id']}/candidates/{first}")
    assert card.status_code == 200 and card.json()["code"] == first
    other = client.post("/organizations", json={"name": "Other", "kind": "employer"}).json()
    db_session.get_one(Organization, other["id"]).verified_at = db_session.get_one(
        Organization, org["id"]
    ).created_at
    db_session.flush()
    assert search(client, other, skill="python").json()[0]["code"] != first

    set_sharing(db_session, user(db_session, ANA), "hidden", consent=False)
    db_session.flush()
    gone = client.get(f"/organizations/{org['id']}/candidates/{first}")
    assert gone.status_code == 404 and error_code(gone) == "candidate_not_found"
    assert [c["level"] for c in search(client, org, skill="python").json()] == ["skills"]


def test_searches_listings_and_views_are_audited(
    client: TestClient, org: dict[str, Any], db_session: Session
) -> None:
    code = search(client, org, skill="python").json()[0]["code"]
    client.get(f"/organizations/{org['id']}/candidates/{code}")
    entries = list(
        db_session.scalars(
            select(AuditEntry)
            .where(AuditEntry.organization_id == org["id"], AuditEntry.action.like("%profile%"))
            .order_by(AuditEntry.created_at)
        )
    )
    assert [e.action for e in entries] == ["profile_listed", "profile_listed", "profile_viewed"]
    assert entries[-1].target_user_id == user(db_session, ANA).id
    assert entries[-1].details == {"code": code}
    searched = db_session.scalars(
        select(AuditEntry).where(AuditEntry.action == "candidates_searched")
    ).one()
    assert searched.details == {"skills": ["python"], "results": 2}


def test_each_organization_has_a_search_limit(
    client: TestClient, org: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(candidates, "SEARCHES_PER_HOUR", 2)
    assert search(client, org, skill="python").status_code == 200
    assert search(client, org, skill="python").status_code == 200
    limited = search(client, org, skill="python")
    assert limited.status_code == 429 and error_code(limited) == "rate_limited"
