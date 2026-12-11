"""Guardrails on the Matching Agent's text when an employer reads it (M14.4,
docs/design/sharing.md; the spec rules out automated hiring decisions).

`comparison_problems(text)` lists what's wrong, as codes:
- `verdict`: a hiring decision or ranking ("hire", "best candidate", « recruter »,
  «توظيف»);
- `personal_trait`: age, gender, origin, nationality, religion, family, disability;
- `quote`: anything in quotation marks (employers never see quotes from a CV or repo).

Words are matched whole, after lower-casing (Arabic: also without a leading و / ب / ل /
ال), so "manages" or «تحسين» never match "man" or «سن». Lists err on the safe side: a
false alarm only means the employer sees the rules' explanation instead of the agent's.
"""

import re

from app.agents.matching import QUOTED

VERDICT_WORDS = frozenset(
    {
        # en
        "hire", "hires", "hired", "hiring", "recruit", "recruiting", "reject", "rejected",
        # fr
        "embaucher", "embauchez", "embauche", "recruter", "recrutez", "rejeter", "rejetez",
        # ar
        "توظيف", "وظف", "وظّف", "تعيين", "عين", "عيّن", "ارفض", "رفض", "رفضه",
    }
)  # fmt: skip
VERDICT_PHRASES = (
    "best candidate", "top candidate", "ideal candidate", "strongest candidate",
    "meilleur candidat", "candidat idéal", "à retenir",
    "أفضل مرشح", "المرشح المثالي", "أقوى مرشح",
)  # fmt: skip
PERSONAL_WORDS = frozenset(
    {
        # en
        "age", "aged", "young", "old", "older", "younger", "gender", "male", "female",
        "man", "woman", "men", "women", "nationality", "religion", "religious", "ethnic",
        "ethnicity", "origin", "race", "married", "pregnant", "disability", "disabled",
        # fr
        "âge", "âgé", "âgée", "jeune", "vieux", "genre", "sexe", "homme", "femme",
        "nationalité", "ethnique", "origine", "marié", "mariée", "enceinte",
        "handicap", "handicapé", "handicapée",
        # ar
        "عمر", "سن", "شاب", "شابة", "جنس", "ذكر", "أنثى", "رجل", "امرأة", "جنسية",
        "دين", "ديانة", "عرق", "أصل", "متزوج", "متزوجة", "حامل", "إعاقة",
    }
)  # fmt: skip
_WORD = re.compile(r"\w+", re.UNICODE)
_AR_PREFIXES = ("وال", "بال", "لل", "ال", "و", "ب", "ل")


def _forms(word: str) -> set[str]:
    """The word and, for Arabic, the word without one leading particle or article."""
    forms = {word}
    for prefix in _AR_PREFIXES:
        if word.startswith(prefix) and len(word) > len(prefix) + 1:
            forms.add(word[len(prefix) :])
    return forms


def comparison_problems(text: str) -> list[str]:
    lowered = text.lower()
    words = {form for w in _WORD.findall(lowered) for form in _forms(w)}
    problems = []
    if words & VERDICT_WORDS or any(p in lowered for p in VERDICT_PHRASES):
        problems.append("verdict")
    if words & PERSONAL_WORDS:
        problems.append("personal_trait")
    if QUOTED.search(text):
        problems.append("quote")
    return problems
