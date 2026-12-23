"""How a person's CV and their code compare (M18.5, D-048): docs/design/evidence-model.md
section 11. Computed when read and stored nowhere; never a status, a score or a category.

- `code_check(links, category, repos_read)`: one skill's value, from its judged links:
  `backed_by_code`, `trace_only`, `cv_only`, `code_only`, `not_checkable` or None.
- `self_described(links)`: whether only the student's own words support a skill (D-050,
  D-051); the student then reads "Described by you" instead of "Demonstrated".
- `is_self_described_only(skills, described, backed, not_checkable)`: whether a saved match
  rests on the student's own words only: it matches at least one required skill that code
  could show, and nothing else supports the required skills it matches.

"On the CV" is any `cv_*` link (a LinkedIn export uses these types too) except education,
"wants to learn", inferred links and experience typed in the app; and a certification that
is only a line on the CV (an uploaded certificate, or a checked link, isn't the CV).
An inferred link to a
repo isn't a mention either: the repo doesn't name the skill.

"The student's own words" (`is_self_described`) are what is on the CV, and what the student
typed in the app (a project, an experience, a skill added by hand) or wrote on their own
website (D-051, M18.12). `code_check` compares the
code with the CV only, so it doesn't use this.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Any, Literal

from app.skills.status_rules import INFERRED, LINK_CHECKED, Link

CodeCheck = Literal["backed_by_code", "trace_only", "cv_only", "code_only", "not_checkable"]

CODE_TYPES: frozenset[str] = frozenset({"repo_code", "repo_language"})
"""The evidence that can show a skill in code; the other `repo_*` types only mention it."""
REPO_TYPES: frozenset[str] = CODE_TYPES | {"repo_dependency", "repo_readme"}
ON_CV_TYPES: frozenset[str] = frozenset(
    {"cv_skills_list", "cv_summary", "cv_experience", "cv_project"}
)
OWN_WORDS_TYPES: frozenset[str] = frozenset({"manual_project", "user_added", "portfolio_project"})
"""Typed in the app, or the text of the student's own website; typed experience is
`cv_experience` with `location.typed`."""
NOT_CHECKABLE_CATEGORIES: frozenset[str] = frozenset(
    {"soft", "spoken_language", "practice", "area"}
)
"""Categories (app/skills/data/README.md) that code can't be expected to show."""


def code_check(
    links: Sequence[Link], category: str | None, *, repos_read: bool
) -> CodeCheck | None:
    """`repos_read`: there are imported repos and the last build read them."""
    if not repos_read:
        return None
    on_cv = any(is_on_cv(link) for link in links)
    in_repos = [link for link in links if link.type in REPO_TYPES and link.reason_code != INFERRED]
    code = [link for link in in_repos if link.type in CODE_TYPES]
    if any(link.judgement == "supports" for link in code):
        return "backed_by_code" if on_cv else "code_only"
    if not on_cv:
        return None
    if category in NOT_CHECKABLE_CATEGORIES and not code:
        return "not_checkable"  # even if a README names it: code couldn't show it
    return "trace_only" if in_repos else "cv_only"


def is_on_cv(link: Link) -> bool:
    if link.type == "certificate":
        # Only a CV or a LinkedIn export gives a section; an uploaded certificate has
        # `field` and `link_status` instead (app/skills/certificate_finder.py).
        return "section" in link.location and link.reason_code not in (LINK_CHECKED, INFERRED)
    return (
        link.type in ON_CV_TYPES
        and link.reason_code not in ("wants_to_learn", INFERRED)
        and link.location.get("typed") is not True
    )


def is_self_described(link: Link) -> bool:
    """The student's own words: on the CV, typed in the app or on their own website. Not an
    uploaded or checked certificate, a self-test or a confirmation."""
    typed_experience = link.type == "cv_experience" and link.location.get("typed") is True
    return link.type in OWN_WORDS_TYPES or typed_experience or is_on_cv(link)


def self_described(links: Sequence[Link]) -> bool:
    """At least one link supports the skill, and every one that does is the student's own
    words. Unlike `code_check`, it needs no imported repo and is the same for every category."""
    supporting = [link for link in links if link.judgement == "supports"]
    return bool(supporting) and all(is_self_described(link) for link in supporting)


def is_self_described_only(
    skills: Sequence[Mapping[str, Any]],
    *,
    described: Collection[str],
    backed: Collection[str],
    not_checkable: Collection[str],
) -> bool:
    """`skills`: a saved match's `details["skills"]`. `described`: the skills the
    student's own words support now. `backed`: those anything else supports (code, an
    uploaded certificate, a self-test, a confirmation...).
    `not_checkable`: the skills code can't show.

    Each matched requirement stands for the skill asked for and, when a narrower one covers
    it (`via`), that one too: "Databases" covered by PostgreSQL can be shown by code. One
    covered by an alternative stands for that alternative."""
    by_id = {s["skill_id"]: s for s in skills}
    could_show = False
    for skill in skills:
        if skill["importance"] != "required":
            continue
        if skill["group"] == "covered_by_alternative":
            skill = by_id.get(skill.get("alternative_id"), skill)
        elif skill["group"] != "matched":
            continue
        covering = {s for s in (skill["skill_id"], skill.get("via")) if s}
        if any(s in backed for s in covering):
            return False
        if all(s in not_checkable for s in covering):
            continue
        if not any(s in described for s in covering):
            return False  # its evidence is gone since the match was saved
        could_show = True
    return could_show
