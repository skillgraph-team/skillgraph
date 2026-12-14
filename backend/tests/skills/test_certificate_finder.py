"""Skills in an uploaded certificate (M12.2): `certificate` findings from its title and
text, carrying the credential link status for the rules (D-043). Text made up."""

import pytest

from app.skills.certificate_finder import find_in_certificate
from app.skills.index import SkillIndex
from tests.fixtures.certificates.layouts import LAYOUTS, RECIPIENT


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def test_the_title_names_the_skill(index: SkillIndex) -> None:
    [finding] = find_in_certificate(
        "Python for Data Science",
        "Coursera\nPython for Data Science\nMarch 5, 2024",
        index,
        link_status="unchecked",
    )
    assert finding.type == "certificate"
    assert finding.quote == "Python for Data Science"
    assert "python" in finding.skill_ids
    assert finding.location == {"field": "title", "line": 1, "link_status": "unchecked"}


def test_only_the_title_counts(index: SkillIndex) -> None:
    # Decided 2026-12-14: the other lines (recipient, issuer, link) gave false skills,
    # "C" from "Awarded to Test Student C" and Software testing from "QA Academy".
    text = (
        "Certificate of Completion\nAwarded to Test Student C\n"
        "Issued by QA Training Academy\nTopics covered: SQL and PostgreSQL"
    )
    assert find_in_certificate("Certificate of Completion", text, index, link_status="none") == []


def test_an_nvidia_style_certificate_names_its_skill(index: SkillIndex) -> None:
    from app.ingestion.certificate_fields import read_fields

    text = (
        "CERTIFICATE OF COMPETENCY\nThis certificate is awarded to\nTest Student\n"
        "for demonstrating competence in the completion of\nFundamentals of Deep Learning"
    )
    [finding] = find_in_certificate(read_fields(text).title, text, index, link_status="none")
    assert finding.skill_ids == ["deep-learning"]


@pytest.mark.parametrize(
    ("text", "skills"),
    [(text, skills) for _, text, _, skills in LAYOUTS],
    ids=[n for n, *_ in LAYOUTS],
)
def test_common_layouts_name_their_skills(index: SkillIndex, text: str, skills: set[str]) -> None:
    from app.ingestion.certificate_fields import read_fields

    title = read_fields(text, recipient=RECIPIENT).title
    found = {
        i for f in find_in_certificate(title, text, index, link_status="none") for i in f.skill_ids
    }
    assert skills <= found
