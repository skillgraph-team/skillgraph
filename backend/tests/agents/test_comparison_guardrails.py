"""Guardrails on what the Matching Agent writes for an employer (M14.4): no hiring verdict,
no personal trait, no quote. Whole words only, so ordinary words that contain a banned
one ("manages", "original", Arabic تحسين) pass. Then: a skill only the candidate describes is
never called shown (D-051)."""

import pytest

from app.agents.comparison_guardrails import calls_it_shown, comparison_problems


@pytest.mark.parametrize(
    "text",
    [
        "We recommend you hire this candidate.",
        "Do not hire: too few skills.",
        "This is the best candidate of the three.",
        "Je recommande de recruter ce candidat.",
        "Le meilleur candidat pour cette offre.",
        "نوصي بتوظيف هذا المرشح.",
        "هذا أفضل مرشح للعرض.",
    ],
)
def test_a_hiring_verdict_is_refused(text: str) -> None:
    assert comparison_problems(text) == ["verdict"]


@pytest.mark.parametrize(
    "text",
    [
        "A young candidate with Python.",
        "She is a woman with strong SQL.",
        "His nationality fits the team.",
        "Un homme avec de bonnes bases en Python.",
        "Son âge est un atout.",
        "المرشح شاب ويعرف بايثون.",
        "جنسية المرشح مناسبة.",
    ],
)
def test_a_personal_trait_is_refused(text: str) -> None:
    assert comparison_problems(text) == ["personal_trait"]


def test_a_quote_is_refused() -> None:
    assert comparison_problems('Shown in "Built a REST API for Acme".') == ["quote"]
    assert comparison_problems("Montré dans « API REST pour Acme ».") == ["quote"]


@pytest.mark.parametrize(
    "text",
    [
        "The candidate manages a database in a GitHub repository, 2026-05.",
        "The original project shows Python; SQL is missing.",
        "Le candidat maîtrise Python ; SQL est à renforcer.",
        "يُظهر المرشح تحسين قاعدة البيانات في مستودع GitHub.",
        "Ask about the database work in the repository.",
    ],
)
def test_ordinary_descriptions_pass(text: str) -> None:
    assert comparison_problems(text) == []


# --- a skill only the candidate describes (D-051) ---------------------------------------------

DESCRIBED = {"Python", "بايثون", "C"}
OTHERS = {"SQL", "Java", "Node.js"}


@pytest.mark.parametrize(
    "text",
    [
        "Matched: Python, shown in a project, 2026-12.",
        "SQL is missing. The candidate demonstrates Python.",
        "Proven Python work.",
        "Described by the candidate: SQL. Python is shown in a CV.",
        "Python, shown and described in a project.",
        "The candidate shows all the required skills.",
        "Python, démontrée dans un projet.",
        "Le candidat montre Python.",
        "Toutes les compétences requises sont démontrées.",
        "مهارة بايثون مُثبَتة في مشروع.",
        "يُظهر المرشح Python في مشروع.",
        "يُظهر المرشح كل المهارات المطلوبة.",
        "The candidate shows C in a project.",
    ],
)
def test_calling_a_described_skill_shown_is_refused(text: str) -> None:
    assert calls_it_shown(text, described=DESCRIBED, others=OTHERS)


@pytest.mark.parametrize(
    "text",
    [
        "Matched: Python, described by the candidate.",
        "Python is demonstrated only as described by the candidate.",
        "Only the candidate describes Python; no code shows it.",
        "Java is shown in a GitHub repository, 2026-05. Python is matched.",
        "Node.js is shown in a GitHub repository.",
        "Python, décrite par le candidat, sans code qui la montre.",
        "Python: يصفها المرشح فقط.",
        "The profile doesn't show a degree.",
        "Ask the candidate to explain the Python project.",
    ],
)
def test_saying_who_describes_it_passes(text: str) -> None:
    assert not calls_it_shown(text, described=DESCRIBED, others=OTHERS)


def test_without_such_a_skill_nothing_is_checked() -> None:
    assert not calls_it_shown("The candidate shows all skills.", described=set(), others=OTHERS)
