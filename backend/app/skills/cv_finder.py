"""Finds skills in a CV's text (M4.2, System A: fixed rules, no AI).

`find_in_cv(text, index, cv_language=...)` returns one `Finding` per sentence that
names at least one skill: the evidence type, the exact quote, where it is, its language
and the skill ids. It doesn't judge the finding (`supports` / `weak`): that's M4.4.

How it works:

1. **Sections.** A line is a heading when, without its bullet, it is a known heading
   ("Skills", "Compétences techniques", "Projets"…, see `HEADINGS`), alone or followed
   by `:` and text ("Skills: Python, SQL"). The heading decides the evidence type of
   the lines under it: skills → `cv_skills_list`, projects → `cv_project`, and so on.
   Text before any heading (name, contact, a one-line profile) counts as `cv_summary`.
   Sections like hobbies or references are skipped. The headings cover the common
   layouts checked in tests/fixtures/cv/layouts.py (Europass, Jake's resume, US
   career-centre headings, French student CVs, LinkedIn exports).
   The first line that isn't a heading is skipped when it looks like a person's name
   ("Ruby Chen" isn't Ruby). In a LinkedIn export, the name, headline and place before
   the first main section are the summary, not part of the side column's Certifications.
2. **Sentences.** Each line is split after `.` `!` `?` `;`, so a long paragraph gives one
   quote per sentence, not one per paragraph.
3. **Skills.** Links, emails and abbreviations like "R&D" are masked first (their words
   are never skills). Matched as described in app/skills/matching.py; in a skills list, short
   words that are also ordinary words ("go", "rest") count even in lowercase.
4. **Quote.** The sentence exactly as written. Longer than 300 characters (the evidence
   model's limit), it is cut at word boundaries around the first skill and marked `…`.
   Its language is detected; a bare list of tools ("Python, SQL") gets the CV's language.

Location is `{"section": <heading as written, or None>, "line": <1-based line number>}`.
The extracted text has no page numbers, so there is no page (T-142).
"""

import re
from typing import Literal

from app.db.values import EvidenceType
from app.ingestion.linkedin import is_linkedin_export
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote, quote_language, sentences, skills_in
from app.skills.normalize import normalize
from app.skills.person_names import looks_like_a_name

CvSection = Literal[
    "skills", "summary", "experience", "project", "education", "certificate", "skip"
]

SECTION_TYPES: dict[CvSection, EvidenceType | None] = {
    "skills": "cv_skills_list",
    "summary": "cv_summary",
    "experience": "cv_experience",
    "project": "cv_project",
    "education": "cv_education",
    "certificate": "certificate",
    "skip": None,
}


def _headings(section: CvSection, words: str) -> dict[str, CvSection]:
    """One heading per line of `words`, written as `normalize` writes it (no accents)."""
    return {line.strip(): section for line in words.strip().splitlines()}


HEADINGS: dict[str, CvSection] = (
    _headings(
        "skills",
        """
        skills
        skill
        top skills
        principales competences
        technical skills
        hard skills
        it skills
        tech stack
        technologies
        tools
        programming languages
        languages
        competences
        competence
        competences techniques
        competences informatiques
        connaissances informatiques
        informatique
        outils
        langages
        langages de programmation
        langues
        core competencies
        key skills
        technical proficiencies
        technical competencies
        computer skills
        personal skills
        digital skills
        job related skills
        skills tools
        skills and tools
        competences cles
        competences numeriques
        competences personnelles
        savoir faire
        """,
    )
    | _headings(
        "summary",
        """
        summary
        professional summary
        profile
        about
        about me
        objective
        profil
        resume
        objectif
        a propos
        a propos de moi
        """,
    )
    | _headings(
        "experience",
        """
        experience
        experiences
        work experience
        professional experience
        employment
        internship
        internships
        volunteering
        volunteer experience
        experience professionnelle
        experiences professionnelles
        parcours professionnel
        stage
        stages
        benevolat
        work history
        employment history
        relevant experience
        related experience
        additional experience
        internship experience
        leadership experience
        leadership
        leadership activities
        leadership and activities
        extracurricular activities
        """,
    )
    | _headings(
        "project",
        """
        project
        projects
        personal projects
        academic projects
        projet
        projets
        projets personnels
        projets academiques
        projets universitaires
        projets realises
        realisations
        projets techniques
        """,
    )
    | _headings(
        "education",
        """
        education
        academic background
        formation
        formations
        etudes
        diplomes
        cursus
        parcours academique
        education and training
        relevant coursework
        coursework
        formation academique
        diplomes et formations
        education et formation
        """,
    )
    | _headings(
        "certificate",
        """
        certifications
        certification
        certificates
        certificats
        certificat
        """,
    )
    | _headings(
        "skip",
        """
        interests
        hobbies
        references
        contact
        coordonnees
        honors-awards
        honors awards
        distinctions
        publications
        centres d interet
        centre d interet
        loisirs
        awards
        honors
        honors and awards
        personal information
        informations personnelles
        """,
    )
)

_BULLETS = "•·▪◦*-–—> \t"


def find_in_cv(text: str, index: SkillIndex, *, cv_language: str | None) -> list[Finding]:
    findings: list[Finding] = []
    section: CvSection = "summary"
    section_name: str | None = None
    lines = text.split("\n")
    header = _linkedin_header(lines) if is_linkedin_export(text) else set()
    name_line_due = True  # the first line that isn't a heading may be the name
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        heading = _heading(line)
        if heading is None and line_number in header:
            # A LinkedIn export's name, headline and place, between the side column and
            # the main sections: the profile's own words (summary), never a certificate.
            section, section_name = "summary", None
            if line_number == min(header) and looks_like_a_name(line):
                continue
        elif heading is None and name_line_due:
            name_line_due = False
            if looks_like_a_name(line):
                continue  # the CV's name line: "Ruby Chen" isn't the Ruby language
        if heading is not None:
            section_name, section, rest_starts = heading
            if not line[rest_starts:].strip():
                continue
        else:
            rest_starts = 0
        evidence_type = SECTION_TYPES[section]
        if evidence_type is None:
            continue

        for start, sentence in sentences(line):
            # The heading itself ("Skills:") is quoted but not searched for skills.
            searched = _masked(sentence[max(0, rest_starts - start) :])
            found = skills_in(searched, index, in_skills_list=section == "skills")
            if not found:
                continue
            quote = cut_quote(sentence, found[0][1])
            findings.append(
                Finding(
                    type=evidence_type,
                    quote=quote,
                    location={"section": section_name, "line": line_number},
                    language=quote_language(quote, cv_language),
                    skill_ids=[skill_id for skill_id, _ in found],
                )
            )
    return findings


# Links, emails and "R&D"-style abbreviations: their words are never skills
# ("github.com/sam" isn't GitHub, "R&D" isn't R).
_NOT_WORDS = re.compile(
    r"\b(?:https?://|www\.)\S+|\S+@\S+\.\w+|\b[\w-]+(?:\.[\w-]+)+/\S*|\b[A-Za-z]&[A-Za-z]\b"
)
_MAIN_SECTIONS = frozenset({"summary", "experience", "education"})


def _masked(text: str) -> str:
    return _NOT_WORDS.sub(lambda match: " " * len(match.group()), text)


def _linkedin_header(lines: list[str]) -> set[int]:
    """Line numbers of a LinkedIn export's name, headline and place: the (up to) three
    lines just before its first main section (Summary, Experience, Education)."""
    for number, line in enumerate(lines, start=1):
        heading = _heading(line.strip())
        if heading is not None and heading[1] in _MAIN_SECTIONS:
            before = [n for n in range(1, number) if lines[n - 1].strip()]
            return set(before[-3:])
    return set()


def _heading(line: str) -> tuple[str, CvSection, int] | None:
    """(heading as written, section, where the text after it starts) or None."""
    stripped = line.lstrip(_BULLETS)
    offset = len(line) - len(stripped)
    candidate, colon, _ = stripped.partition(":")
    section = HEADINGS.get(normalize(candidate))
    if section is None:
        return None
    rest_starts = offset + len(candidate) + len(colon) if colon else len(line)
    return candidate.strip(), section, rest_starts
