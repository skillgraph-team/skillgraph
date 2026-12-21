"""Cohort analytics (M15.3, D-026, docs/design/institutions.md §3–§4). Needs the test
database. Students are made with factories and linked directly.

A verified university with two cohorts:
- A: 21 students. git: 10 claimed + 11 demonstrated. python: 12 claimed.
  rust: 10 demonstrated.
- B: 3 students (below the minimum group). rust: 1 claimed.

Checks: correct figures for A; B withheld entirely; the one-hidden-cell row hides a
second cell; and the known combining case: the university-wide rust count (11) minus
A's visible 10 would single out B's one student, so it's hidden.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import Cohort, InstitutionLink, Organization, Skill
from tests.api.test_profile import error_code, log_in, sign_up
from tests.db.factories import (
    make_opportunity,
    make_requirement,
    make_skill,
    make_user,
    make_user_skill,
)

STAFF, OUTSIDER = "staff@uni.example", "outsider@example.com"


def student(session: Session, cohort: Cohort, skills: dict[str, str]) -> None:
    user = make_user(session)
    for skill_id, status in skills.items():
        make_user_skill(session, user, session.get_one(Skill, skill_id), status=status)
    session.add(
        InstitutionLink(user_id=user.id, cohort_id=cohort.id, consented_at=datetime.now(UTC))
    )


@pytest.fixture
def uni(client: TestClient, db_session: Session) -> dict[str, Any]:
    for skill_id in ("git", "python", "rust", "docker"):
        make_skill(db_session, id=skill_id, name_en=skill_id.title())
    sign_up(client, OUTSIDER)
    sign_up(client, STAFF)
    body: dict[str, Any] = client.post(
        "/organizations", json={"name": "Université", "kind": "university"}
    ).json()
    org = db_session.get_one(Organization, body["id"])
    org.verified_at = org.created_at
    a = Cohort(organization_id=org.id, name="A", code="AAAAAAAA")
    b = Cohort(organization_id=org.id, name="B", code="BBBBBBBB")
    db_session.add_all([a, b])
    db_session.flush()
    for n in range(21):
        skills = {"git": "claimed" if n < 10 else "demonstrated"}
        if n < 12:
            skills["python"] = "claimed"
        if n >= 11:
            skills["rust"] = "demonstrated"
        student(db_session, a, skills)
    student(db_session, b, {"rust": "claimed"})
    student(db_session, b, {})
    student(db_session, b, {})
    posting = make_opportunity(db_session, title="Data intern")
    make_requirement(db_session, posting, skill_id="python", importance="required")
    make_requirement(
        db_session, posting, skill_id="docker", importance="required", raw_text="Docker"
    )
    db_session.flush()
    body |= {"a": str(a.id), "b": str(b.id), "posting": str(posting.id)}
    return body


def analytics(client: TestClient, uni: dict[str, Any], **params: Any):  # type: ignore[no-untyped-def]
    return client.get(f"/organizations/{uni['id']}/analytics", params=params)


def row(body: dict[str, Any], skill_id: str) -> dict[str, Any] | None:
    return next((r for r in body["skills"] if r["skill_id"] == skill_id), None)


def test_a_cohort_gets_correct_figures(client: TestClient, uni: dict[str, Any]) -> None:
    body = analytics(client, uni, cohort_id=uni["a"]).json()
    assert body["students"] == 21 and not body["withheld"]
    python, rust = row(body, "python"), row(body, "rust")
    assert python is not None and rust is not None
    assert python["names"]["en"] == "Python"
    assert (python["total"], python["claimed"], python["demonstrated"]) == (12, 12, None)
    assert (rust["total"], rust["demonstrated"]) == (10, 10)


def test_one_hidden_cell_hides_a_second(client: TestClient, uni: dict[str, Any]) -> None:
    git = row(analytics(client, uni, cohort_id=uni["a"]).json(), "git")
    assert git is not None and git["total"] == 21
    # assessed (0) is hidden, so the smaller visible cell (claimed, 10) is hidden too:
    # otherwise 21 - 11 - 10 would show the hidden one.
    assert (git["claimed"], git["demonstrated"], git["assessed"]) == (None, 11, None)


def test_a_small_group_is_withheld_entirely(client: TestClient, uni: dict[str, Any]) -> None:
    body = analytics(client, uni, cohort_id=uni["b"]).json()
    assert body == {
        "cohort_id": uni["b"],
        "students": None,
        "withheld": True,
        "skills": [],
        "gaps": [],
    }


def test_combining_filters_cant_single_out_a_student(
    client: TestClient, uni: dict[str, Any]
) -> None:
    whole = analytics(client, uni).json()
    rust = row(whole, "rust")
    # University-wide: 11 have rust (10 in A, 1 in B). A shows 10, so showing 11 here
    # would reveal B's one student. The cells that would do so are hidden.
    assert rust is None or (rust["total"] is None and rust["claimed"] is None)
    # Group size: 24 overall, A shows 21, B is withheld: 24 - 21 = 3 would reveal B's size.
    assert whole["students"] is None and not whole["withheld"]
    git = row(whole, "git")
    assert git is not None and git["total"] == 21  # nothing in B: safe to show


def test_gaps_against_a_posting(client: TestClient, uni: dict[str, Any]) -> None:
    body = analytics(client, uni, cohort_id=uni["a"], posting_id=uni["posting"]).json()
    [gaps] = body["gaps"]
    assert gaps["title"] == "Data intern"
    docker = next(s for s in gaps["skills"] if s["skill_id"] == "docker")
    assert docker["missing"] == 21
    assert docker["matched"] is None and docker["to_strengthen"] is None
    for item in gaps["skills"]:
        cells = [item[k] for k in ("matched", "to_strengthen", "missing")]
        assert all(c is None or c >= 10 for c in cells)
        assert cells.count(None) != 1, "a lone hidden cell could be worked out"


def test_only_the_institution_sees_its_figures(client: TestClient, uni: dict[str, Any]) -> None:
    log_in(client, OUTSIDER)
    assert analytics(client, uni).status_code == 404
    employer = client.post("/organizations", json={"name": "Acme", "kind": "employer"}).json()
    refused = client.get(f"/organizations/{employer['id']}/analytics")
    assert refused.status_code == 403 and error_code(refused) == "not_allowed"


def test_a_posting_without_requirements_is_a_conflict_not_a_crash(
    client: TestClient, uni: dict[str, Any], db_session: Session
) -> None:
    """Audit fix: this was an unhandled 500."""
    bare = make_opportunity(db_session, title="No requirements yet")
    response = analytics(client, uni, cohort_id=uni["a"], posting_id=str(bare.id))
    assert response.status_code == 409 and error_code(response) == "no_requirements"
