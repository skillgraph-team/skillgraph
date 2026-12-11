"""Guardrails on what the Matching Agent writes for an employer (M14.4): no hiring verdict,
no personal trait, no quote. Whole words only, so ordinary words that contain a banned
one ("manages", "original", Arabic تحسين) pass."""

import pytest

from app.agents.comparison_guardrails import comparison_problems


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
