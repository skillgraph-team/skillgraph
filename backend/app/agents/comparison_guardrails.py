"""Guardrails on the Matching Agent's text when an employer reads it (M14.4,
docs/design/sharing.md; the spec rules out automated hiring decisions).

`comparison_problems(text)` lists what's wrong, as codes:
- `verdict`: a hiring decision or ranking ("hire", "best candidate", « recruter »,
  «توظيف»);
- `personal_trait`: age, gender, origin, nationality, religion, family, disability;
- `quote`: anything in quotation marks (employers never see quotes from a CV or repo).

`calls_it_shown(text, described, others)` (D-051): whether a sentence says that a skill only
the candidate describes is shown, demonstrated or proven, without saying in that sentence who
describes it (the phrases the prompt gives: "described by the candidate" and its French and
Arabic forms). `described` and `others` are the names of the posting's skills, in every
language. A sentence about "the skills" in general counts too, unless it names another one.

Words are matched whole, after lower-casing (Arabic: also without a leading و / ب / ل /
ال), so "manages" or «تحسين» never match "man" or «سن». Lists err on the safe side: a
false alarm only means the employer sees the rules' explanation instead of the agent's.
"""

import re
from collections.abc import Collection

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


SHOWN_STEMS = (
    "show", "demonstrat", "prove", "proving",
    "montr", "démontr", "prouv",
    "مثبت", "أثبت", "يثبت", "تثبت", "يظهر", "تظهر", "ظهر", "برهن",
)  # fmt: skip
SAYS_WHO = re.compile(
    r"described (?:only )?by the candidate|only the candidate describes"
    r"|décrite?s? (?:uniquement |seulement )?par l[ea] candidate?"
    r"|seule? l[ea] candidate? (?:l[ae]s? |l['’])?décri"
    r"|[يت]صف(?:ه|ها|هما|هم)? المرشح|وصف(?:ه|ها)? المرشح|موصوف\w* (?:فقط )?من (?:قبل )?المرشح"
)
_SKILLS_IN_GENERAL = ("skill", "compétence", "مهار")
_ARABIC_MARKS = re.compile(r"[\u064b-\u0652]")
"""Vowel signs: مُثبَتة and مثبتة are the same word."""
_SENTENCE_END = re.compile(r"(?<=[.!?;؟؛])\s+|\n+")
_SHORT_NAME = 3
"""Names this short ("C", "Go") are matched with their capitals, so "go" isn't a skill."""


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


def calls_it_shown(text: str, *, described: Collection[str], others: Collection[str]) -> bool:
    if not described:
        return False
    for sentence in _SENTENCE_END.split(_ARABIC_MARKS.sub("", text)):
        lowered = sentence.lower()
        words = {form for w in _WORD.findall(lowered) for form in _forms(w)}
        if not any(w.startswith(SHOWN_STEMS) for w in words) or SAYS_WHO.search(lowered):
            continue
        if any(_names(sentence, name) for name in described):
            return True
        in_general = any(w.startswith(_SKILLS_IN_GENERAL) for w in words)
        if in_general and not any(_names(sentence, name) for name in others):
            return True
    return False


def _names(sentence: str, name: str) -> bool:
    flags = re.IGNORECASE if len(name) > _SHORT_NAME else 0
    prefix = "|".join(_AR_PREFIXES)
    name = re.escape(_ARABIC_MARKS.sub("", name))
    return re.search(rf"(?<!\w)(?:{prefix})?{name}(?!\w)", sentence, flags) is not None
