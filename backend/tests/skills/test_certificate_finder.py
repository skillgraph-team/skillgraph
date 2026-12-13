"""Skills in an uploaded certificate (M12.2): `certificate` findings from its title and
text, carrying the credential link status for the rules (D-043). Text made up."""

import pytest

from app.skills.certificate_finder import find_in_certificate
from app.skills.index import SkillIndex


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


def test_text_lines_count_when_the_title_names_nothing(index: SkillIndex) -> None:
    found = find_in_certificate(
        "Certificate of Completion", "Topics covered: SQL and PostgreSQL", index, link_status="none"
    )
    assert [(f.location["field"], f.quote) for f in found] == [
        ("text", "Topics covered: SQL and PostgreSQL")
    ]
    assert {"sql", "postgresql"} <= set(found[0].skill_ids)
