"""Checks the skill labels in eval/data/labels/ (M1.6) against the evidence model.

Every status and confidence must be what sections 4 and 5 give for the label's own
links, context types must never support, and a repo-language link must follow the
10 % / owned / not-a-fork rule on the profile's real data.
"""

import csv
import re

import pytest

from app.skills.status_rules import CONTEXT_TYPES, Link, compute
from app.skills.taxonomy import DATA_DIR
from eval.labels import ProfileLabels, load_labels
from eval.profiles import load_profiles

LABELS = load_labels()
PROFILES = {p.id: p for p in load_profiles()}
with (DATA_DIR / "skills.csv").open(encoding="utf-8") as f:
    SKILL_IDS = {row["id"] for row in csv.DictReader(f)}
SHARE = re.compile(r"^(?P<language>.+) (?P<share>\d+(?:\.\d)?)%$")


def test_every_profile_has_labels() -> None:
    assert sorted(label.profile_id for label in LABELS) == sorted(PROFILES)


@pytest.mark.parametrize("labels", LABELS, ids=lambda p: p.profile_id)
def test_labels_use_known_skills_once_each(labels: ProfileLabels) -> None:
    ids = [s.skill_id for s in labels.skills]
    assert len(set(ids)) == len(ids)
    assert set(ids) <= SKILL_IDS
    assert labels.labeled_by == "claude-code"


@pytest.mark.parametrize("labels", LABELS, ids=lambda p: p.profile_id)
def test_status_and_confidence_follow_the_rules_from_the_links(labels: ProfileLabels) -> None:
    for skill in labels.skills:
        assert skill.links, skill.skill_id
        assert skill.reason.strip(), skill.skill_id
        links = [
            Link(
                evidence_id=str(i),
                source_id=link.source,
                type=link.type,
                judgement=link.judgement,
                reason_code=link.reason_code,
            )
            for i, link in enumerate(skill.links)
        ]
        result = compute(links)
        assert (skill.status, skill.confidence) == (result.status, result.confidence), (
            skill.skill_id
        )


@pytest.mark.parametrize("labels", LABELS, ids=lambda p: p.profile_id)
def test_links_point_at_the_profile_and_follow_the_per_type_rules(
    labels: ProfileLabels,
) -> None:
    profile = PROFILES[labels.profile_id]
    repos = {r.full_name.split("/")[1]: r for r in (profile.github.repos if profile.github else [])}
    for skill in labels.skills:
        for link in skill.links:
            if link.type in CONTEXT_TYPES:
                assert link.judgement == "weak", skill.skill_id
            if link.source == "cv":
                assert link.type.startswith("cv_") or link.type == "certificate"
                continue
            assert link.source.startswith("repo:"), link.source
            repo = repos[link.source.removeprefix("repo:")]
            assert link.type.startswith("repo_")
            if link.type == "repo_language":
                match = SHARE.match(link.where)
                assert match, link.where
                share = repo.language_shares[match["language"]]
                assert float(match["share"]) == share
                ok = share >= 10 and not repo.is_fork
                assert (link.judgement == "supports") == ok, (skill.skill_id, link.where)
