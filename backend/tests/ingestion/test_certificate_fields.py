"""Reading a certificate's title, issuer, date and credential (M12.2). All text made up."""

import pytest

from app.ingestion.certificate_fields import read_fields
from tests.fixtures.certificates.layouts import LAYOUTS, RECIPIENT
from tests.fixtures.certificates.texts import CERT_EN, CERT_FR, CERT_PLAIN


def test_an_english_certificate() -> None:
    fields = read_fields(CERT_EN)
    assert fields.title == "Python for Data Science"
    assert fields.issuer == "Coursera"
    assert fields.issued_on == "2024-03-05"
    assert fields.credential_url == "https://coursera.org/verify/ABCD1234EFGH"
    assert fields.credential_id == "ABCD1234EFGH"


def test_a_french_certificate() -> None:
    fields = read_fields(CERT_FR)
    assert fields.title == "Développez des applications web avec Django"
    assert fields.issuer == "OpenClassrooms"
    assert fields.issued_on == "2025-03-12"
    assert fields.credential_url is None
    assert fields.credential_id == "OC-2025-77881"


def test_issued_by_and_an_iso_date() -> None:
    fields = read_fields(CERT_PLAIN)
    assert fields.title == "Introduction to SQL"
    assert fields.issuer == "Example Academy"
    assert fields.issued_on == "2023-11-02"
    assert (fields.credential_url, fields.credential_id) == (None, None)


def test_nothing_recognisable() -> None:
    fields = read_fields("Thank you\nfor your order")
    assert fields.title == "Thank you"  # the first line, for the user to correct
    assert (fields.issuer, fields.issued_on) == (None, None)


def test_a_generic_heading_is_not_the_title() -> None:
    text = "Certificate of Completion\nDocker Fundamentals\nAwarded to Test Student C"
    assert read_fields(text).title == "Docker Fundamentals"


def test_a_generic_french_heading_is_not_the_title() -> None:
    text = "Attestation de réussite\nLes bases de Docker\nDécernée à Étudiant Test B"
    assert read_fields(text).title == "Les bases de Docker"


def test_an_nvidia_style_certificate() -> None:
    # Reported 2026-12-14: a Deep Learning Institute certificate added no skill, because
    # "Certificate of Competency" was taken as its title. Text made up, same layout.
    text = (
        "CERTIFICATE OF COMPETENCY\nThis certificate is awarded to\nTest Student\n"
        "for demonstrating competence in the completion of\nFundamentals of Deep Learning\n"
        "Senior Director, Developer Programs, NVIDIA"
    )
    fields = read_fields(text)
    assert fields.title == "Fundamentals of Deep Learning"
    assert fields.issuer == "NVIDIA"


# Common issuers' layouts (tests/fixtures/certificates/layouts.py), checked 2026-12-14:
# 10 of these 14 gave a wrong title before, so their skills were lost.
@pytest.mark.parametrize(
    ("text", "title"),
    [(text, title) for _, text, title, _ in LAYOUTS],
    ids=[n for n, *_ in LAYOUTS],
)
def test_common_layouts_give_the_course_title(text: str, title: str) -> None:
    assert read_fields(text, recipient=RECIPIENT).title == title


def test_a_name_before_the_course_is_skipped_even_without_the_display_name() -> None:
    text = "Certificate of Completion\nSam Example\nIntro to Machine Learning\nJanuary 1, 2026"
    assert read_fields(text).title == "Intro to Machine Learning"


def test_a_course_named_like_a_person_is_kept_when_it_is_the_only_line() -> None:
    assert read_fields("Certificate of Completion\nData Visualization\nJanuary 1, 2026").title == (
        "Data Visualization"
    )
