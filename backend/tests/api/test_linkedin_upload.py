"""Uploading a LinkedIn "Save to PDF" export (M12.5, D-043): the CV upload recognises it
and keeps it as a source of kind `linkedin_pdf`, read like a CV. Needs the test database.
"""

import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from sqlalchemy.orm import Session

from app.skills.taxonomy import load_taxonomy
from tests.api.test_profile import log_in, sign_up
from tests.fixtures.linkedin.exports import CV_WITH_LINKEDIN_LINK, EXPORT_EN

EMAIL = "linkedin-student@example.com"


@pytest.fixture
def skill_list(db_session: Session) -> None:
    load_taxonomy(db_session)


def pdf(text: str) -> bytes:
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=11)
    for line in text.splitlines():
        doc.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(doc.output())


def upload(client: TestClient, text: str) -> dict[str, object]:
    files = {"file": ("profile.pdf", pdf(text), "application/pdf")}
    response = client.post("/sources/cv", files=files)
    assert response.status_code in (200, 201), response.text
    return response.json()  # type: ignore[no-any-return]


@pytest.mark.usefixtures("skill_list")
def test_an_export_becomes_a_linkedin_source_with_cv_evidence(client: TestClient) -> None:
    sign_up(client, EMAIL)
    log_in(client, EMAIL)
    source = upload(client, EXPORT_EN)
    assert source["kind"] == "linkedin_pdf"

    built = client.post("/skills/build")
    assert built.status_code == 200, built.text
    found = {skill["skill_id"] for skill in built.json()}
    assert {"python", "docker", "fastapi", "aws"} <= found
    listed = client.get("/sources").json()
    assert [s["kind"] for s in listed] == ["linkedin_pdf"]


def test_a_normal_cv_stays_a_cv(client: TestClient) -> None:
    sign_up(client, EMAIL)
    log_in(client, EMAIL)
    assert upload(client, CV_WITH_LINKEDIN_LINK)["kind"] == "cv"
