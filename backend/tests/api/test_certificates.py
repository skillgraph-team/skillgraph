"""Certificate uploads (M12.2, D-033, D-043). Needs the test database. The certificates
are made up; PDFs are drawn here with fpdf (English and French).
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from sqlalchemy.orm import Session

from app.api.certificates import get_credential_fetcher
from app.config import get_settings
from app.ingestion.safe_fetch import SafeFetcher
from app.main import app
from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import ENTRIES, log_in, sign_up
from tests.fixtures.certificates.texts import CERT_EN, CERT_FR, CERT_PLAIN
from tests.ingestion.test_credential_pages import coursera, fetcher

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


# --- the credential link check (M12.3, D-045) ---------------------------------------------


@pytest.fixture
def issuer_site(student: TestClient) -> Iterator[list[httpx.Request]]:
    """The issuer answers from the saved made-up page; the requests made are recorded."""
    requests: list[httpx.Request] = []
    fake: SafeFetcher = fetcher(coursera, requests)
    app.dependency_overrides[get_credential_fetcher] = lambda: fake
    try:
        yield requests
    finally:
        app.dependency_overrides.pop(get_credential_fetcher, None)


def check(client: TestClient, source_id: str) -> Any:
    response = client.post(f"/sources/{source_id}/certificate-check")
    assert response.status_code == 200, response.text
    return response.json()["details"]


def certificate_evidence(client: TestClient, skill: str) -> Any:
    built = client.post("/skills/build").json()
    found = next(s for s in built if s["skill_id"] == skill)
    return found, next(e for e in found["evidence"] if e["type"] == "certificate")


def test_a_matching_credential_is_link_checked(
    student: TestClient, issuer_site: list[httpx.Request]
) -> None:
    student.patch("/profile", json={"display_name": "Sam Example"})
    source = upload(student, CERT_EN).json()

    details = check(student, source["id"])
    assert details["link_status"] == "checked"
    assert details["link_check"]["reason"] == "matched"
    assert details["link_check"]["issuer"] == "coursera"

    skill, evidence = certificate_evidence(student, "python")
    assert evidence["reason_code"] == "certificate_link_checked"
    assert evidence["judgement"] == "supports"
    assert (skill["status"], skill["confidence"]) == ("claimed", "high")  # never assessed


def test_a_mismatched_name_fails(student: TestClient, issuer_site: list[httpx.Request]) -> None:
    student.patch("/profile", json={"display_name": "Alex Other"})
    source = upload(student, CERT_EN).json()

    details = check(student, source["id"])
    assert (details["link_status"], details["link_check"]["reason"]) == (
        "mismatch",
        "name_differs",
    )
    _, evidence = certificate_evidence(student, "python")
    assert (evidence["reason_code"], evidence["judgement"]) == (
        "certificate_link_mismatch",
        "weak",
    )


def test_an_unsupported_domain_is_refused(
    student: TestClient, issuer_site: list[httpx.Request]
) -> None:
    student.patch("/profile", json={"display_name": "Sam Example"})
    text = CERT_EN.replace("https://coursera.org/verify/", "http://127.0.0.1/verify/")
    source = upload(student, text).json()

    details = check(student, source["id"])
    assert (details["link_status"], details["link_check"]["reason"]) == (
        "unchecked",
        "unsupported_issuer",
    )
    assert issuer_site == []  # no request was made


def test_no_link_or_someone_elses_certificate(
    student: TestClient, issuer_site: list[httpx.Request]
) -> None:
    source = upload(student, CERT_PLAIN).json()
    assert check(student, source["id"])["link_status"] == "none"
    missing = student.post("/sources/00000000-0000-0000-0000-000000000001/certificate-check")
    assert (missing.status_code, missing.json()["detail"]["code"]) == (404, "not_found")


def test_the_students_own_name_is_never_the_title(student: TestClient) -> None:
    # A name the "looks like a name" rule misses (a lowercase "del"): the display name
    # catches it (Kaggle-style layout, name before the course).
    student.patch("/profile", json={"display_name": "Maria del Carmen López García"})
    text = "Certificate of Completion\nMaria del Carmen López García\nIntro to Machine Learning"
    assert upload(student, text).json()["title"] == "Intro to Machine Learning"
