"""Skills in a portfolio's pages (M12.4, D-043): one `portfolio_project` finding per
heading or sentence naming skills, with the page address and heading. No database: the
skill index is built from the CSV files. All text is made up.
"""

import pytest

from app.skills.index import SkillIndex
from app.skills.portfolio_finder import find_in_portfolio

PAGES = [
    {
        "url": "https://sam.example/",
        "title": "Sam Example",
        "sections": [
            {
                "heading": "Booking app",
                "text": "Built a booking app with React and Firebase for a local gym.\n"
                "Wrote the payment flow in TypeScript.",
            }
        ],
    },
    {
        "url": "https://sam.example/projects",
        "title": "Projects",
        "sections": [{"heading": "Weather dashboard (Vue.js)", "text": "Shows charts."}],
    },
]


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def test_each_sentence_and_heading_naming_skills_is_a_finding(index: SkillIndex) -> None:
    found = find_in_portfolio(PAGES, index)
    assert all(f.type == "portfolio_project" for f in found)
    by_quote = {f.quote: f for f in found}

    react = by_quote["Built a booking app with React and Firebase for a local gym."]
    assert {"react", "firebase"} <= set(react.skill_ids)
    assert react.location == {
        "url": "https://sam.example/",
        "heading": "Booking app",
        "field": "text",
        "line": 1,
    }
    assert "typescript" in by_quote["Wrote the payment flow in TypeScript."].skill_ids

    vue = by_quote["Weather dashboard (Vue.js)"]
    assert vue.location["field"] == "heading"
    assert vue.location["url"] == "https://sam.example/projects"
    assert react.language == "en"


def test_nothing_without_pages(index: SkillIndex) -> None:
    assert find_in_portfolio([], index) == []
