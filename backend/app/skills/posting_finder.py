"""The rule-based requirement extractor (M7.2, System A): reads a posting's text and
returns what it asks for (`PostingRequirements`, app/opportunities/requirements.py).

    find_requirements(text, index)   # index: app/skills/index.py

How it works, step by step:
1. Split the text into lines and sort each line into a section, from the heading above
   it (`HEADINGS`): `required` ("Required", "Minimum qualifications", "What we're looking
   for", "Profil recherché", …), `nice` ("Nice to have", "Preferred qualifications",
   "Compétences souhaitées", …), `missions` ("You will",
   "Missions", …), or `intro` before any heading. A heading can carry its content after
   a colon ("Un plus : Docker, JavaScript.").
2. Skills: every skill-list name or alias in a line (`skills_in`, the same matching as
   the CV finder). Importance from the section: `required` gives required; `nice`,
   `missions` and `intro` give nice-to-have (tools a mission mentions are often used on
   the job rather than asked for). A skill found twice keeps its highest importance, with
   the first line it was found in at that importance.
3. Experience: a line outside the missions that says "experience" / « expérience », or
   gives a number of years. `min_years` is the lowest number the line accepts
   ("0 to 2 years" → 0, "6 months to 2 years" → 0.5, "no previous experience" → 0).
   Months alone don't count: "a 2-month internship" is the internship's length.
4. Qualifications: a line outside the missions with a degree or study word
   (`QUALIFICATION_WORDS`: student, master, licence, BTS, école, bootcamp, …).
5. Experience and qualifications in the `required` section or the intro are required
   (the intro is where "junior, 0 to 2 years" usually is); in `nice`, nice-to-have.

`raw_text` is the line as written (bullet sign removed), cut to the quote length.
Only English and French postings exist (D-030).
"""

import re
from typing import Literal

from app.db.values import Importance
from app.opportunities.requirements import (
    ExperienceRequirement,
    PostingRequirements,
    QualificationRequirement,
    SkillRequirement,
)
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote, skills_in
from app.skills.normalize import normalize, tokens

Section = Literal["intro", "missions", "required", "nice"]

_HEADING_TEXT: dict[Section, tuple[str, ...]] = {
    "required": (
        "Required", "Requirements", "Profile", "Your profile", "You have", "Who you are",
        "Profil", "Profil recherché", "Votre profil", "Compétences requises", "Prérequis",
        # Common in postings (checked 2026-12-14, tests/fixtures/postings/headings.py):
        "Qualifications", "Required qualifications", "Minimum qualifications",
        "Basic qualifications", "Required skills", "Skills", "Your skills", "Must have",
        "What we're looking for", "What you'll need", "What you bring", "What you'll bring",
        "About you", "Profil souhaité", "Qualifications requises", "Ce que nous recherchons",
        "Qui êtes-vous", "Compétences", "Vos compétences",
    ),
    "nice": (
        "Nice to have", "A plus", "Bonus", "Un plus", "Atouts", "Serait un plus",
        "Preferred qualifications", "Preferred", "Preferred skills", "Desired qualifications",
        "Desired skills", "Bonus points", "Pluses", "Compétences souhaitées", "Les plus",
        "Ce serait un plus", "Idéalement",
    ),
    "missions": (
        "You will", "What you'll do", "Your missions", "Responsibilities", "Topic",
        "Missions", "Vos missions", "Sujet", "Ce que vous ferez",
        "Key responsibilities", "What you'll be doing", "The role", "Your role",
        "Job description", "Duties", "Description du poste", "Le poste",
        "Missions principales", "Vos responsabilités",
    ),
}  # fmt: skip
HEADINGS: dict[str, Section] = {
    normalize(text): section for section, texts in _HEADING_TEXT.items() for text in texts
}
"""Normalized heading -> section. A line is a heading when it is one of these, alone or
followed by a colon."""

QUALIFICATION_WORDS = frozenset(
    """
    student students etudiant etudiante etudiants degree diplome diplomee bachelor master
    licence bts dut ecole graduate graduates bootcamp formation certification
    certifications
    """.split()  # noqa: SIM905
)
"""Normalized words that make a line a qualification. "BUT" (the French degree) is
checked apart, in capitals only, because "but" is an ordinary English word."""

_BULLET = re.compile(r"^[-•*]\s*")
_MONTHS = ("month", "months", "mois")
_YEARS = ("year", "years", "an", "ans", "annee", "annees")
_UNIT = "|".join((*_MONTHS, *_YEARS))
_RANGE = re.compile(rf"\b(\d+)\s+(?:({_UNIT})\s+)?(?:to|a)\s+\d+\s+({_UNIT})\b")
_AMOUNT = re.compile(rf"\b(\d+)\s+({_UNIT})\b")
_ONE_YEAR = re.compile(r"\b(?:a|one|un|une)\s+(?:year|an|annee)\b")
_NO_EXPERIENCE = re.compile(r"\b(?:no previous|no prior|aucune|sans)\s+experience\b")

_RANK: dict[Importance, int] = {"required": 2, "nice_to_have": 1}


def find_requirements(text: str, index: SkillIndex) -> PostingRequirements:
    skills: dict[str, SkillRequirement] = {}
    experience: list[ExperienceRequirement] = []
    qualifications: list[QualificationRequirement] = []
    for section, line in _lines(text):
        skill_importance: Importance = "required" if section == "required" else "nice_to_have"
        for skill_id, words in skills_in(line, index, in_skills_list=section == "nice"):
            found = SkillRequirement(
                skill_id=skill_id, importance=skill_importance, raw_text=cut_quote(line, words)
            )
            old = skills.get(skill_id)
            if old is None or _RANK[found.importance] > _RANK[old.importance]:
                skills[skill_id] = found
        if section == "missions":
            continue
        importance: Importance = "nice_to_have" if section == "nice" else "required"
        raw_text = cut_quote(line, line)
        is_experience, min_years = experience_in(line)
        if is_experience:
            experience.append(
                ExperienceRequirement(importance=importance, raw_text=raw_text, min_years=min_years)
            )
        if is_qualification(line):
            qualifications.append(
                QualificationRequirement(importance=importance, raw_text=raw_text)
            )
    return PostingRequirements(
        skills=list(skills.values()), experience=experience, qualifications=qualifications
    )


def experience_in(line: str) -> tuple[bool, float | None]:
    """(whether the line is about experience, the lowest number of years it accepts)."""
    folded = normalize(line)
    names_experience = "experience" in folded.split()
    if _NO_EXPERIENCE.search(folded):
        return True, 0.0
    if match := _RANGE.search(folded):
        unit = match.group(2) or match.group(3)
        if unit in _YEARS or names_experience:
            return True, _years(match.group(1), unit)
    if (match := _AMOUNT.search(folded)) and match.group(2) in _YEARS:
        # a lone number of months is the internship's length ("a 2-month internship")
        return True, float(match.group(1))
    if names_experience:
        return True, 1.0 if _ONE_YEAR.search(folded) else None
    return False, None


def is_qualification(line: str) -> bool:
    words = tokens(line)
    return any(key in QUALIFICATION_WORDS for _, key in words) or any(
        original == "BUT" for original, _ in words
    )


def _years(number: str, unit: str) -> float:
    value = float(number)
    return value / 12 if unit in _MONTHS else value


def _lines(text: str) -> list[tuple[Section, str]]:
    """(section, content) for each non-empty line that isn't only a heading."""
    out: list[tuple[Section, str]] = []
    section: Section = "intro"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not _BULLET.match(line):
            head, colon, rest = line.partition(":")
            heading = HEADINGS.get(normalize(head if colon else line))
            if heading is not None:
                section = heading
                line = rest.strip() if colon else ""
                if not line:
                    continue
        out.append((section, _BULLET.sub("", line)))
    return out
