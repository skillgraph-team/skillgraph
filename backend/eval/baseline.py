"""System A, the rule-based baseline, run on one test profile without a database (M4.7).

It does what `build_profile` (app/services/skill_profile.py) does for a user, on the
profile's data instead of saved sources: the CV finder and the repo finder find
evidence, `judge` marks each link `supports` or `weak`, and `compute` gives each skill
its status and confidence. Same functions as the app, so the score is System A's.
The CV is one source (`cv`), each repo another (its name). System A infers nothing,
so no skill is `inferred_only`.
"""

from collections import defaultdict
from datetime import date

from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.judge import judge
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from eval.profiles import TestProfile
from eval.scoring import SystemSkill

EVAL_DATE = date(2026, 11, 29)
"""'Today' for the repo finder's recency weight, fixed so runs are repeatable. The
weight doesn't change status or confidence."""


def found_evidence(profile: TestProfile, index: SkillIndex) -> list[tuple[str, Finding]]:
    """Every piece of evidence the rules find, with its source (`cv` or the repo's name),
    in a fixed order: piece number n is evidence `e<n>` (also used by eval/match.py)."""
    found: list[tuple[str, Finding]] = [
        ("cv", f) for f in find_in_cv(profile.cv_text, index, cv_language=profile.language)
    ]
    if profile.github:
        for repo in profile.github.repos:
            findings = find_in_repo(
                repo, index, github_username=profile.github.username, today=EVAL_DATE
            )
            found += [(repo.full_name, f) for f in findings]
    return found


def baseline_links(found: list[tuple[str, Finding]]) -> dict[str, list[Link]]:
    """Each skill's judged links (`judge`), by skill id."""
    links: dict[str, list[Link]] = defaultdict(list)
    for number, (source, finding) in enumerate(found):
        judged = judge(finding.type, finding.quote, finding.location)
        for skill_id in finding.skill_ids:
            links[skill_id].append(
                Link(
                    evidence_id=f"e{number}",
                    source_id=source,
                    type=finding.type,
                    judgement=judged.judgement,
                    reason_code=judged.reason_code,
                    location=finding.location,
                )
            )
    return links


def run_baseline(profile: TestProfile, index: SkillIndex | None = None) -> list[SystemSkill]:
    index = index or SkillIndex.from_csv()
    links = baseline_links(found_evidence(profile, index))
    results = []
    for skill_id, skill_links in sorted(links.items()):
        result = compute(skill_links)
        results.append(
            SystemSkill(skill_id=skill_id, status=result.status, confidence=result.confidence)
        )
    return results
