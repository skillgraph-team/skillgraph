"""Tests for finding skills in CV text (M4.2): which CV section each sentence is in
(that decides the evidence type), which skills it names, and the exact quote. No
database: the skill index is built from the CSV files. All CV text is made up.
"""

import pytest

from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from tests.fixtures.cv.layouts import EUROPASS, FRENCH, JAKE, LINKEDIN, US_HEADINGS


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def by_type(findings: list[Finding]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for finding in findings:
        out.setdefault(finding.type, []).extend(finding.skill_ids)
    return out


EN_CV = """Sam Example
Computer science student looking for a backend internship.
Skills: Python, FastAPI, PostgreSQL and Docker.
Experience: intern at Example Startup, where I wrote REST endpoints for the team.
Project: a library management app built with Django and tested with pytest."""

FR_CV = """Camille Exemple
Étudiante en informatique à la recherche d'un stage en développement web.
Compétences : Python, Django, PostgreSQL et le développement de tests.
Expérience : stagiaire chez Exemple SARL, où j'ai écrit des API pour l'équipe.
Projet : une application de gestion de bibliothèque avec une base de données."""


def test_english_cv_with_inline_headings(index: SkillIndex) -> None:
    found = by_type(find_in_cv(EN_CV, index, cv_language="en"))
    assert found == {
        "cv_summary": ["backend-development"],
        "cv_skills_list": ["python", "fastapi", "postgresql", "docker"],
        "cv_experience": ["rest-api"],
        "cv_project": ["django", "pytest"],
    }


def test_french_cv_with_inline_headings(index: SkillIndex) -> None:
    found = by_type(find_in_cv(FR_CV, index, cv_language="fr"))
    assert found == {
        "cv_summary": ["web-development"],
        "cv_skills_list": ["python", "django", "postgresql"],
        "cv_experience": ["api-design"],
        "cv_project": ["databases"],
    }


def test_a_heading_on_its_own_line_applies_to_the_lines_below() -> None:
    cv = """PROFIL
Développeuse passionnée.
COMPÉTENCES TECHNIQUES
• Java, Spring Boot
• Git
Expériences professionnelles
– Stage : développement d'une API REST en Java avec Spring Boot.
FORMATION
Licence Informatique – module Bases de données
Certifications
AWS Certified Cloud Practitioner
Centres d'intérêt
Photographie, Python le serpent"""
    found = by_type(find_in_cv(cv, SkillIndex.from_csv(), cv_language="fr"))
    assert found == {
        "cv_skills_list": ["java", "spring-boot", "git"],
        "cv_experience": ["rest-api", "java", "spring-boot"],
        "cv_education": ["databases"],
        "certificate": ["aws", "cloud-computing"],
    }


def test_each_finding_keeps_the_exact_sentence_and_where_it_is(index: SkillIndex) -> None:
    findings = find_in_cv(EN_CV, index, cv_language="en")
    project = next(f for f in findings if f.type == "cv_project")
    assert project.quote == (
        "Project: a library management app built with Django and tested with pytest."
    )
    assert project.location == {"section": "Project", "line": 5}
    assert project.language == "en"


def test_one_sentence_with_several_skills_is_one_finding_without_repeats(
    index: SkillIndex,
) -> None:
    cv = "Projects\nBuilt a REST API with FastAPI and PostgreSQL, and tested the FastAPI app."
    findings = find_in_cv(cv, index, cv_language="en")
    assert [f.skill_ids for f in findings] == [["rest-api", "fastapi", "postgresql"]]


def test_longest_name_wins(index: SkillIndex) -> None:
    cv = "Skills: Spring Boot, React Native, Microsoft SQL Server"
    assert by_type(find_in_cv(cv, index, cv_language="en")) == {
        "cv_skills_list": ["spring-boot", "react-native", "sql-server"]
    }


def test_short_ambiguous_words_count_in_a_skills_list(index: SkillIndex) -> None:
    cv = "Languages: C, R, Go, Rust"
    assert by_type(find_in_cv(cv, index, cv_language="en")) == {
        "cv_skills_list": ["c", "r", "go", "rust"]
    }


def test_short_ambiguous_words_in_prose_only_count_when_capitalized(
    index: SkillIndex,
) -> None:
    cv = """Experience
I go to meetups and rest on weekends; c'est la vie, j'ai un tableau de bord.
Wrote a small HTTP server in C and a CLI in Go."""
    findings = find_in_cv(cv, index, cv_language="en")
    assert [f.skill_ids for f in findings] == [["c", "go"]]
    assert findings[0].location["line"] == 3


def test_text_before_any_heading_counts_as_summary(index: SkillIndex) -> None:
    findings = find_in_cv("Data analysis and SQL enthusiast.", index, cv_language="en")
    assert [(f.type, f.skill_ids) for f in findings] == [("cv_summary", ["data-analysis", "sql"])]


def test_long_lines_are_split_into_sentences(index: SkillIndex) -> None:
    cv = (
        "Experience\nWorked on the payments team for six months. "
        "Wrote integration tests in Python. Organised the office party."
    )
    findings = find_in_cv(cv, index, cv_language="en")
    assert [f.quote for f in findings] == ["Wrote integration tests in Python."]


def test_quotes_longer_than_300_characters_are_cut_at_a_word(index: SkillIndex) -> None:
    filler = "very " * 80
    cv = f"Projects\nA {filler}long description that finally mentions Kubernetes at the end"
    [finding] = find_in_cv(cv, index, cv_language="en")
    assert len(finding.quote) <= 300
    assert "Kubernetes" in finding.quote
    assert finding.quote.startswith("…")
    assert finding.quote.removeprefix("…") in cv


def test_quote_language_falls_back_to_the_cv_language(index: SkillIndex) -> None:
    """A bare list of tools has no English or French words in it."""
    [finding] = find_in_cv("Compétences\nPython, SQL", index, cv_language="fr")
    assert finding.language == "fr"


def test_nothing_found_gives_an_empty_list(index: SkillIndex) -> None:
    assert find_in_cv("Sam Example\nHobbies\nHiking", index, cv_language="en") == []
    assert find_in_cv("", index, cv_language="en") == []


# --- LinkedIn exports (M12.5, D-043): read with the CV types ---------------------------------


def test_a_linkedin_export_maps_its_sections_to_the_cv_types(index: SkillIndex) -> None:
    from tests.fixtures.linkedin.exports import EXPORT_EN, EXPORT_FR

    en = by_type(find_in_cv(EXPORT_EN, index, cv_language="en"))
    assert {"python", "docker", "fastapi"} <= set(en["cv_skills_list"])  # Top Skills
    assert "aws" in en["certificate"]  # Certifications
    assert {"fastapi", "postgresql"} <= set(en["cv_experience"])  # Experience

    fr = by_type(find_in_cv(EXPORT_FR, index, cv_language="fr"))
    assert {"python", "django"} <= set(fr["cv_skills_list"])  # Principales compétences
    assert {"django", "postgresql"} <= set(fr["cv_experience"])  # Expérience


# Common CV layouts (tests/fixtures/cv/layouts.py), checked 2026-12-14.


def _by_line(text: str, index: SkillIndex) -> dict[str, Finding]:
    """The finding for each line, keyed by the line's text (one finding per line here)."""
    lines = text.split("\n")
    return {lines[f.location["line"] - 1]: f for f in find_in_cv(text, index, cv_language="en")}


def _all_skills(text: str, index: SkillIndex) -> set[str]:
    return {s for f in find_in_cv(text, index, cv_language="en") for s in f.skill_ids}


def test_a_name_that_is_a_skill_is_not_a_skill(index: SkillIndex) -> None:
    assert "ruby" not in _all_skills(EUROPASS, index)  # "Ruby Chen", the first line


def test_r_and_d_is_not_the_r_language(index: SkillIndex) -> None:
    found = _by_line(JAKE, index)
    assert "Example University R&D Lab" not in found
    assert (
        "r"
        in found[
            "Languages: Java, Python, C/C++, SQL (Postgres), JavaScript, HTML/CSS, R"
        ].skill_ids
    )


def test_a_profile_link_is_not_a_skill(index: SkillIndex) -> None:
    contact = (
        "123-456-7890 | julia.martin@example.com | linkedin.com/in/jmartin | github.com/jmartin"
    )
    assert contact not in _by_line(JAKE, index)


def test_europass_headings(index: SkillIndex) -> None:
    found = _by_line(EUROPASS, index)
    assert found["Python, SQL, Power BI, Excel, Git"].type == "cv_skills_list"  # Digital skills
    assert found["Agile project management (Scrum), technical writing"].type == "cv_skills_list"
    assert found[
        "Built weekly reports in Power BI and automated data cleaning with Python."
    ].type == ("cv_experience")


def test_french_projects_heading(index: SkillIndex) -> None:
    found = _by_line(FRENCH, index)
    assert (
        found["Application mobile de gestion de budget en Flutter et Firebase."].type
        == "cv_project"
    )


def test_us_career_centre_headings(index: SkillIndex) -> None:
    found = _by_line(US_HEADINGS, index)
    assert (
        found["Network administration, Linux, Bash scripting, Cisco IOS"].type == "cv_skills_list"
    )
    work = "Configured Cisco switches and automated user onboarding with PowerShell."
    assert found[work].type == "cv_experience"
    assert found["Computer Networks, Network Security, Operating Systems"].type == "cv_education"
    assert "LEADERSHIP EXPERIENCE" not in found  # a heading is never evidence


def test_cisco_ios_is_not_apple_ios(index: SkillIndex) -> None:
    skills = _all_skills(US_HEADINGS, index)
    assert "cisco" in skills
    assert "ios" not in skills


def test_a_linkedin_exports_headline_is_not_a_certificate(index: SkillIndex) -> None:
    found = _by_line(LINKEDIN, index)
    assert found["Computer Science student | Data & AI"].type == "cv_summary"
    assert found["AWS Certified Cloud Practitioner"].type == "certificate"
