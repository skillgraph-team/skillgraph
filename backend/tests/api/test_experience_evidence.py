"""API tests for typed experience as evidence (M4.11, D-033): an experience entry counts
exactly like a CV's experience section. Its role and description become `cv_experience`
evidence located as typed in the app; editing or deleting the entry updates the skills.
Needs the test database. The CV is a made-up fixture file."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Evidence, Source, UserSkillEvidence
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import error_code, sign_up

CV = Path(__file__).resolve().parents[1] / "fixtures" / "cv" / "cv_en.pdf"


@pytest.fixture
def student(client: TestClient, db_session: Session) -> TestClient:
    load_taxonomy(db_session)
    sign_up(client, "worker@example.com")
    return client


def skills(client: TestClient) -> dict[str, dict[str, Any]]:
    return {s["skill_id"]: s for s in client.get("/skills").json()}


def add(client: TestClient, description: str, role: str = "Intern") -> dict[str, Any]:
    response = client.post(
        "/profile/experience",
        json={"organization": "Acme", "role": role, "description": description},
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


@pytest.mark.parametrize(
    "description",
    [
        "Built a REST API with FastAPI for the billing team.",
        "Développé une API REST avec FastAPI pour l'équipe facturation.",
    ],
)
def test_a_concrete_description_is_demonstrated_medium(
    student: TestClient, description: str
) -> None:
    add(student, description)

    fastapi = skills(student)["fastapi"]
    assert (fastapi["status"], fastapi["confidence"]) == ("demonstrated", "medium")
    [evidence] = fastapi["evidence"]
    assert evidence["type"] == "cv_experience"
    assert evidence["quote"] in description


@pytest.mark.parametrize("description", ["Familiar with Docker.", "Notions de Docker."])
def test_a_vague_description_is_claimed_low(student: TestClient, description: str) -> None:
    add(student, description)

    docker = skills(student)["docker"]
    assert (docker["status"], docker["confidence"]) == ("claimed", "low")


def test_the_evidence_says_it_was_typed_in_the_app(
    student: TestClient, db_session: Session
) -> None:
    entry = add(student, "Wrote data pipelines in Python.", role="Data engineering intern")

    evidence = db_session.scalars(select(Evidence).where(Evidence.type == "cv_experience")).all()
    assert evidence
    for row in evidence:
        assert row.location["typed"] is True
        assert row.location["experience_id"] == entry["id"]
        assert row.location["field"] in ("role", "description")


def test_editing_and_deleting_the_entry_updates_the_skills(
    student: TestClient, db_session: Session
) -> None:
    entry = add(student, "Built a REST API with FastAPI.")
    assert "fastapi" in skills(student)

    student.put(
        f"/profile/experience/{entry['id']}",
        json={
            "organization": "Acme",
            "role": "Intern",
            "description": "Built dashboards in React.",
        },
    )
    after_edit = skills(student)
    assert "fastapi" not in after_edit and "react" in after_edit

    assert student.delete(f"/profile/experience/{entry['id']}").status_code == 204
    assert skills(student) == {}
    # no skill is ever left without evidence
    assert db_session.scalars(select(UserSkillEvidence)).all() == []


def test_a_cv_and_a_typed_entry_about_the_same_job_are_two_sources(student: TestClient) -> None:
    with CV.open("rb") as f:
        student.post("/sources/cv", files={"file": ("cv.pdf", f, "application/pdf")})
    student.post("/skills/build")
    assert "django" in skills(student)
    from_cv = len(skills(student)["django"]["evidence"])

    add(student, "Built a booking site with Django.")

    django = skills(student)["django"]
    assert len(django["evidence"]) == from_cv + 1
    assert {e["type"] for e in django["evidence"]} >= {"cv_experience"}


def test_experience_sources_are_not_listed_or_deletable_as_sources(
    student: TestClient, db_session: Session
) -> None:
    add(student, "Built a REST API with FastAPI.")
    source = db_session.scalar(select(Source).where(Source.kind == "manual_experience"))
    assert source is not None

    assert student.get("/sources").json() == []
    response = student.delete(f"/sources/{source.id}")
    assert (response.status_code, error_code(response)) == (404, "not_found")


def test_an_entry_without_a_description_still_saves(student: TestClient) -> None:
    response = student.post("/profile/experience", json={"organization": "Acme"})

    assert response.status_code == 201
    assert skills(student) == {}
