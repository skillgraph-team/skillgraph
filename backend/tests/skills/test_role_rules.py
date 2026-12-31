"""The role rules (M21.1): the lists are sound, a role needs its core skill, and test
profiles and postings land on the role a person would name."""

import csv
import json
from pathlib import Path

import pytest

from app.skills.index import SkillIndex
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import ProfileSkill, parents_of
from app.skills.roles import DATA, closest_roles, rank_roles, read_roles

EVAL = Path(__file__).parents[2] / "eval" / "data"


def rows(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


PARENTS = parents_of((r["child_id"], r["parent_id"]) for r in rows("relations.csv"))


def claimed(*skill_ids: str) -> list[ProfileSkill]:
    return [ProfileSkill(skill_id=s, status="demonstrated", confidence="high") for s in skill_ids]


def ranked(*skill_ids: str) -> list[str]:
    return [f.role.id for f in rank_roles(claimed(*skill_ids), read_roles(), parents=PARENTS)]


def test_every_role_is_named_in_three_languages_and_asks_for_known_skills() -> None:
    known = {r["id"] for r in rows("skills.csv")}
    roles = read_roles()
    assert len({r.id for r in roles}) == len(roles) == len(rows("roles.csv"))
    assert {r["role_id"] for r in rows("role_skills.csv")} == {r.id for r in roles}
    for role in roles:
        assert all(role.names[lang].strip() for lang in ("en", "fr", "ar")), role.id
        asked = [s.skill_id for s in role.requirements.skills]
        assert set(asked) <= known, role.id
        assert len(set(asked)) == len(asked), role.id
        required = [s for s in role.requirements.skills if s.importance == "required"]
        assert 3 <= len(required) <= 4, role.id
        assert role.requirements.skills[0].importance == "required", role.id  # the core skill


def test_a_narrower_skill_covers_a_broad_one() -> None:
    fits = rank_roles(claimed("django", "postgresql", "rest-api", "github"), read_roles(),
                      parents=PARENTS)  # fmt: skip
    assert (fits[0].role.id, fits[0].result.category) == ("backend-developer", "strong")


def test_a_role_is_not_listed_without_its_core_skill() -> None:
    assert "mobile-developer" not in ranked("django", "postgresql", "rest-api", "github")
    assert "mobile-developer" in ranked("flutter")
    assert ranked() == []
    assert ranked("teamwork") == []


@pytest.mark.parametrize(
    ("profile", "role"),
    [("p01", "backend-developer"), ("p02", "data-analyst"), ("p03", "frontend-developer"),
     ("p06", "machine-learning-engineer"), ("p07", "cloud-engineer"), ("p08", "mobile-developer"),
     ("p09", "security-analyst"), ("p10", "embedded-developer"), ("p11", "qa-engineer"),
     ("p14", "systems-technician"), ("p15", "full-stack-developer"), ("p16", "game-developer")],
)  # fmt: skip
def test_the_first_role_of_the_labelled_profiles(profile: str, role: str) -> None:
    labels = json.loads((EVAL / "labels" / f"{profile}.json").read_text(encoding="utf-8"))
    skills = [
        ProfileSkill(skill_id=s["skill_id"], status=s["status"], confidence=s["confidence"])
        for s in labels["skills"]
    ]
    assert rank_roles(skills, read_roles(), parents=PARENTS)[0].role.id == role


@pytest.mark.parametrize(
    ("posting", "roles"),
    [("o01", {"backend-developer"}), ("o03", {"frontend-developer"}), ("o06", {"devops-engineer"}),
     ("o11", {"mobile-developer"}), ("o17", {"cloud-engineer"}), ("o21", {"data-engineer"}),
     ("o23", {"systems-technician"}), ("o32", {"embedded-developer"})],
)  # fmt: skip
def test_a_posting_belongs_to_the_role_it_is_closest_to(posting: str, roles: set[str]) -> None:
    data = json.loads((EVAL / "opportunities" / "postings.json").read_text(encoding="utf-8"))
    postings = data if isinstance(data, list) else data["postings"]
    text = next(p["description"] for p in postings if p["id"] == posting)
    asked = find_requirements(text, SkillIndex.from_csv())
    assert closest_roles(asked, read_roles(), parents=PARENTS) == roles


def test_a_posting_unlike_every_role_belongs_to_none() -> None:
    asked = find_requirements("Required: French, communication.", SkillIndex.from_csv())
    assert closest_roles(asked, read_roles(), parents=PARENTS) == set()
