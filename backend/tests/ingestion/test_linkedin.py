"""Recognising a LinkedIn "Save to PDF" export (M12.5). All text is made up."""

import pytest

from app.ingestion.linkedin import is_linkedin_export
from tests.fixtures.linkedin.exports import CV_WITH_LINKEDIN_LINK, EXPORT_EN, EXPORT_FR


@pytest.mark.parametrize("text", [EXPORT_EN, EXPORT_FR])
def test_an_export_is_recognised(text: str) -> None:
    assert is_linkedin_export(text)


def test_a_cv_with_a_linkedin_link_is_not_an_export() -> None:
    assert not is_linkedin_export(CV_WITH_LINKEDIN_LINK)


def test_an_export_needs_its_footer() -> None:
    without_footer = "\n".join(
        line for line in EXPORT_EN.splitlines() if not line.startswith("Page ")
    )
    assert not is_linkedin_export(without_footer)
