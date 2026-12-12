"""A person confirms a skill (M11.12, D-040). Needs the test database.

Students and the verified employer Acme come from test_candidates.py: ANA shares her
profile with evidence (python demonstrated), BOB shares skills. Python has a quiz with
one question; ANA took it and passed.
- Only members of a verified employer or university open the assessments, with keys.
- Attempts are never shown without the student's consent.
- A confirmation makes the skill `assessed`; deleting it removes `assessed`.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assessment, AuditEntry, Organization, Skill, Source
from tests.api.test_candidates import ANA, EMPLOYER, OUTSIDER, org, search, user  # noqa: F401, F811
from tests.api.test_profile import error_code, log_in
from tests.db.factories import make_answer, make_assessment, make_attempt, make_question

Org = dict[str, Any]
"""The `org` fixture's value (test_candidates.py)."""


@pytest.fixture
def quiz(org: Org, db_session: Session) -> Assessment:  # noqa: F811
    assessment = make_assessment(db_session, db_session.get_one(Skill, "python"))
    question = make_question(db_session, assessment)
    attempt = make_attempt(db_session, user(db_session, ANA), assessment)
    make_answer(db_session, attempt, question, chosen_option=2, correct=False)
    return assessment


def ana_code(client: TestClient, org: Org) -> str:  # noqa: F811
    log_in(client, EMPLOYER)
    found = search(client, org, skill="python").json()
    return str(next(c["code"] for c in found if c["level"] == "skills_with_evidence"))


def python_skill(client: TestClient) -> dict[str, Any]:
    log_in(client, ANA)
    skills = client.get("/skills").json()
    return next(s for s in skills if s["skill_id"] == "python")


def confirm(client: TestClient, org: Org, code: str, quiz: Assessment):  # type: ignore[no-untyped-def]  # noqa: F811
    log_in(client, EMPLOYER)
    return client.post(
        f"/organizations/{org['id']}/candidates/{code}/confirm",
        json={"skill_id": "python", "assessment_id": str(quiz.id)},
    )


def test_members_open_the_assessments_with_their_keys(
    client: TestClient,
    org: Org,  # noqa: F811
    quiz: Assessment,
    db_session: Session,
) -> None:
    kit = client.get(f"/organizations/{org['id']}/assessments", params={"skill_id": "python"})
    assert kit.status_code == 200, kit.text
    body = kit.json()
    assert body["assessments"] == [{"id": str(quiz.id), "format": "quiz"}]
    [question] = body["questions"]
    assert question["correct_option"] == 1 and question["explanation"]["fr"]
    log_in(client, OUTSIDER)
    url = f"/organizations/{org['id']}/assessments"
    assert client.get(url, params={"skill_id": "python"}).status_code == 404
    log_in(client, EMPLOYER)
    db_session.get_one(Organization, org["id"]).verified_at = None
    db_session.flush()
    refused = client.get(url, params={"skill_id": "python"})
    assert refused.status_code == 403 and error_code(refused) == "not_allowed"


def test_attempts_need_the_students_consent(
    client: TestClient,
    org: Org,  # noqa: F811
    quiz: Assessment,
    db_session: Session,
) -> None:
    code = ana_code(client, org)
    url = f"/organizations/{org['id']}/candidates/{code}/attempts"
    refused = client.get(url, params={"skill_id": "python"})
    assert refused.status_code == 403 and error_code(refused) == "attempts_not_shared"

    log_in(client, ANA)
    assert client.get("/profile/attempts-sharing").json() == {"consented_at": None}
    assert client.put("/profile/attempts-sharing", json={"consent": True}).json()["consented_at"]

    log_in(client, EMPLOYER)
    [attempt] = client.get(url, params={"skill_id": "python"}).json()
    assert attempt["passed"] is True
    assert attempt["answers"][0]["chosen_option"] == 2 and attempt["answers"][0]["correct"] is False
    assert "attempts_viewed" in db_session.scalars(select(AuditEntry.action)).all()

    log_in(client, ANA)
    client.put("/profile/attempts-sharing", json={"consent": False})
    log_in(client, EMPLOYER)
    assert client.get(url, params={"skill_id": "python"}).status_code == 403


def test_a_confirmation_makes_the_skill_assessed(
    client: TestClient,
    org: Org,  # noqa: F811
    quiz: Assessment,
    db_session: Session,
) -> None:
    assert python_skill(client)["status"] == "demonstrated"
    confirmed = confirm(client, org, ana_code(client, org), quiz)
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["organization"] == "Acme"

    skill = python_skill(client)
    assert skill["status"] == "assessed"
    [evidence] = [e for e in skill["evidence"] if e["type"] == "assessment"]
    assert (evidence["reason_code"], evidence["judgement"]) == ("assessment_confirmed", "supports")
    assert evidence["location"]["organization"] == "Acme" and evidence["location"]["confirmed_at"]
    assert "skill_confirmed" in db_session.scalars(select(AuditEntry.action)).all()

    again = confirm(client, org, ana_code(client, org), quiz)
    assert again.status_code == 409 and error_code(again) == "already_confirmed"


def test_deleting_the_confirmation_removes_assessed(
    client: TestClient,
    org: Org,  # noqa: F811
    quiz: Assessment,
    db_session: Session,
) -> None:
    confirm(client, org, ana_code(client, org), quiz)
    source = db_session.scalars(select(Source).where(Source.kind == "confirmation")).one()
    log_in(client, ANA)
    [listed] = [s for s in client.get("/sources").json() if s["kind"] == "confirmation"]
    assert listed["title"] == "Acme"
    assert client.delete(f"/sources/{source.id}").status_code == 204
    # Deleting recomputes from the remaining evidence: nothing gives `assessed` any more.
    assert all(s["status"] != "assessed" for s in client.get("/skills").json())


def test_only_a_checker_confirms_and_only_a_matching_assessment(
    client: TestClient,
    org: Org,  # noqa: F811
    quiz: Assessment,
    db_session: Session,
) -> None:
    code = ana_code(client, org)
    log_in(client, OUTSIDER)
    response = client.post(
        f"/organizations/{org['id']}/candidates/{code}/confirm",
        json={"skill_id": "python", "assessment_id": str(quiz.id)},
    )
    assert response.status_code == 404
    log_in(client, EMPLOYER)
    wrong = client.post(
        f"/organizations/{org['id']}/candidates/{code}/confirm",
        json={"skill_id": "postgresql", "assessment_id": str(quiz.id)},
    )
    assert wrong.status_code == 404 and error_code(wrong) == "not_found"
    assert python_skill(client)["status"] == "demonstrated"
