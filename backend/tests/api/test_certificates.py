"""Certificate uploads (M12.2, D-033, D-043). Needs the test database. The certificates
are made up; PDFs are drawn here with fpdf (English and French).
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from sqlalchemy.orm import Session

from app.config import get_settings
from app.main import app
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import ENTRIES, log_in, sign_up
from tests.fixtures.certificates.texts import CERT_EN, CERT_FR

EMAIL = "certificate-student@example.com"


def pdf(text: str) -> bytes:
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=12)
    for line in text.splitlines():
        doc.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(doc.output())


@pytest.fixture
def student(client: TestClient, db_session: Session, tmp_path: Path) -> Iterator[TestClient]:
    load_taxonomy(db_session)
    settings = get_settings().model_copy(update={"upload_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: settings
    sign_up(client, EMAIL)
    log_in(client, EMAIL)
    try:
        yield client
    finally:
        app.dependency_overrides.pop(get_settings, None)


def upload(client: TestClient, text: str, **form: str) -> Any:
    files = {"file": ("certificate.pdf", pdf(text), "application/pdf")}
    return client.post("/sources/certificate", files=files, data=form)


@pytest.mark.parametrize(
    ("text", "title", "issuer", "skill"),
    [
        (CERT_EN, "Python for Data Science", "Coursera", "python"),
        (CERT_FR, "Développez des applications web avec Django", "OpenClassrooms", "django"),
    ],
)
def test_a_certificate_becomes_a_source_with_its_fields_and_evidence(
    student: TestClient, text: str, title: str, issuer: str, skill: str
) -> None:
    response = upload(student, text)
    assert response.status_code == 201, response.text
    source = response.json()
    assert source["kind"] == "certificate"
    assert source["title"] == title
    assert source["details"]["issuer"] == issuer
    assert source["details"]["link_status"] == "unchecked"

    built = student.post("/skills/build").json()
    found = next(s for s in built if s["skill_id"] == skill)
    assert found["status"] == "claimed"  # a certificate is a claim (evidence model §2)
    assert {e["type"] for e in found["evidence"]} == {"certificate"}


def test_linked_to_an_education_entry(student: TestClient) -> None:
    entry = student.post("/profile/education", json=ENTRIES["education"][0]).json()
    source = upload(student, CERT_EN, education_id=entry["id"]).json()
    assert source["education_id"] == entry["id"]

    moved = student.put(f"/sources/{source['id']}/certificate-link", json={})
    assert moved.status_code == 200
    assert moved.json()["education_id"] is None


def test_someone_elses_entry_or_two_links_are_refused(student: TestClient) -> None:
    other = "00000000-0000-0000-0000-000000000001"
    assert upload(student, CERT_EN, education_id=other).status_code == 404
    both = upload(student, CERT_EN, education_id=other, experience_id=other)
    assert (both.status_code, both.json()["detail"]["code"]) == (422, "one_entry_link")
    assert student.get("/sources").json() == []


def test_other_file_types_are_refused(student: TestClient) -> None:
    files = {"file": ("x.gif", b"GIF89a nope", "image/gif")}
    response = student.post("/sources/certificate", files=files)
    assert (response.status_code, response.json()["detail"]["code"]) == (
        415,
        "unsupported_file_type",
    )
