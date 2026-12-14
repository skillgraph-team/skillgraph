"""Tests for the rule-based requirement extractor (M7.2, System A), on made-up postings in
English and French (postings are en / fr only, D-030), and on the committed postings.

- Sections: skills under "Required" / « Profil » are required; under "Nice to have" /
  « Un plus : » (heading or inline) nice-to-have; only in the missions or the intro,
  nice-to-have. A skill in two places keeps the higher importance.
- Experience: the lowest number of years a line accepts, months only inside a range,
  "no previous experience" is 0, and an internship's length is not experience.
- Qualifications: study and degree words; the French "BUT" only in capitals.
"""

import json

import pytest

from app.opportunities.requirements import PostingRequirements
from app.opportunities.seed import SEED_FILE
from app.skills.index import SkillIndex
from app.skills.posting_finder import experience_in, find_requirements, is_qualification
from tests.fixtures.postings.headings import POSTINGS

ENGLISH = """We build a booking platform. A 6-month internship in the backend team.

You will
- Build REST endpoints with FastAPI.
- Write tests with pytest.

Required
- Student in computer science (third year or master's).
- Python and SQL.
- At least 1 year of experience with Git (internships count).

Nice to have: Docker, Python.
"""

FRENCH = """Stage de 6 mois dans l'équipe web.

Vos missions
- Développer des fonctionnalités en PHP avec Symfony.

Profil recherché
- Étudiant(e) en licence pro, BUT ou master en informatique.
- PHP et MySQL.
- Une première expérience en agence.

Un plus : Docker, JavaScript.
"""


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def by_importance(found: PostingRequirements) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {"required": set(), "nice_to_have": set()}
    for skill in found.skills:
        out[skill.importance].add(skill.skill_id)
    return out


def test_english_posting_sorts_skills_by_section(index: SkillIndex) -> None:
    found = by_importance(find_requirements(ENGLISH, index))
    assert {"python", "sql", "git"} <= found["required"]
    assert {"fastapi", "pytest", "docker"} <= found["nice_to_have"]
    assert "python" not in found["nice_to_have"]  # required wins over the later "Nice to have"


def test_french_posting_sorts_skills_by_section(index: SkillIndex) -> None:
    found = by_importance(find_requirements(FRENCH, index))
    assert {"php", "mysql"} <= found["required"]
    assert {"symfony", "docker", "javascript"} <= found["nice_to_have"]


def test_a_skill_keeps_the_line_that_asks_for_it(index: SkillIndex) -> None:
    found = find_requirements(ENGLISH, index)
    python = next(s for s in found.skills if s.skill_id == "python")
    assert python.raw_text == "Python and SQL."  # the line as written, without the bullet


def test_experience_and_qualifications_from_the_requirements(index: SkillIndex) -> None:
    english = find_requirements(ENGLISH, index)
    assert [(e.importance, e.min_years) for e in english.experience] == [("required", 1.0)]
    assert [q.raw_text for q in english.qualifications] == [
        "Student in computer science (third year or master's)."
    ]
    french = find_requirements(FRENCH, index)
    assert [(e.raw_text, e.min_years) for e in french.experience] == [
        ("Une première expérience en agence.", None)
    ]
    assert [q.raw_text for q in french.qualifications] == [
        "Étudiant(e) en licence pro, BUT ou master en informatique."
    ]


def test_nothing_from_the_missions_counts_as_experience_or_qualification(
    index: SkillIndex,
) -> None:
    text = "Missions\n- Mentor master's students and share your experience.\n"
    found = find_requirements(text, index)
    assert found.experience == [] and found.qualifications == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Full-time role for a junior developer (0 to 2 years of experience).", (True, 0.0)),
        ("CDI, profil junior (0 à 2 ans d'expérience).", (True, 0.0)),
        ("6 months to 2 years of experience (internships count).", (True, 0.5)),
        ("At least 1 year of experience with Java.", (True, 1.0)),
        ("At least a year of experience in support.", (True, 1.0)),
        ("Junior profiles (0 to 2 years) welcome.", (True, 0.0)),
        ("Curious and willing to learn. No previous experience required.", (True, 0.0)),
        ("Une première expérience avec Spark.", (True, None)),
        ("A 2-month summer internship.", (False, None)),
        ("Stage de 4 à 6 mois dans l'équipe qualité.", (False, None)),
        ("Python and SQL.", (False, None)),
    ],
)
def test_experience_in_a_line(line: str, expected: tuple[bool, float | None]) -> None:
    assert experience_in(line) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Master's student in data science.", True),
        ("BTS SIO option SISR, BUT Réseaux et télécoms ou équivalent.", True),
        ("École d'ingénieurs ou master en informatique.", True),
        ("Python, but any language is fine.", False),  # "but" in lower case is a word
        ("React and TypeScript.", False),
    ],
)
def test_qualification_words(line: str, expected: bool) -> None:
    assert is_qualification(line) is expected


def test_every_committed_posting_asks_for_at_least_one_skill(index: SkillIndex) -> None:
    postings = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    for posting in postings:
        found = find_requirements(posting["description"], index)
        required = [s for s in found.skills if s.importance == "required"]
        assert required, posting["id"]
        for item in [*found.skills, *found.experience, *found.qualifications]:
            assert item.raw_text in posting["description"] or item.raw_text.endswith("…")


# Common posting headings (tests/fixtures/postings/headings.py), checked 2026-12-14.
COMMON = {
    "us-university-form": ({"python", "sql"}, {"docker", "aws"}),
    "big-tech": ({"java", "python"}, {"apache-spark", "kafka"}),
    "startup": ({"postgresql", "linux", "git"}, {"kubernetes", "terraform"}),
    "french": ({"php", "symfony", "mysql"}, {"docker", "redis"}),
}


@pytest.mark.parametrize("name", list(COMMON))
def test_common_headings_say_what_is_required(index: SkillIndex, name: str) -> None:
    required, nice = COMMON[name]
    found = find_requirements(POSTINGS[name], index)
    importance = {s.skill_id: s.importance for s in found.skills}
    assert {skill: importance.get(skill) for skill in required} == dict.fromkeys(
        required, "required"
    )
    assert {skill: importance.get(skill) for skill in nice} == dict.fromkeys(nice, "nice_to_have")
