"""Checks the curated postings and the relevance labels in eval/data/opportunities/ (M1.7).

The postings are both the matching test set and the seed the app loads (M7.1), so each
one must fit the `opportunities` table. The relevance labels are the answer key for
matching precision, so every pair must point at a real profile and posting.
"""

from collections import Counter

import pytest

from app.db.models.opportunities import Opportunity
from eval.opportunities import Posting, load_postings, load_relevance
from eval.profiles import load_profiles

POSTINGS = load_postings()
LABELS = load_relevance()
PROFILE_IDS = {p.id for p in load_profiles()}


def test_at_least_25_postings_with_unique_ids() -> None:
    assert len(POSTINGS) >= 25
    ids = [p.id for p in POSTINGS]
    assert len(set(ids)) == len(ids)


def test_postings_are_in_english_and_french_and_include_both_kinds() -> None:
    # D-030: postings are en or fr only; the slice's Arabic postings are dropped (T-236).
    languages = Counter(p.language for p in POSTINGS)
    assert set(languages) == {"en", "fr"}
    assert languages["fr"] >= 8
    assert {p.kind for p in POSTINGS} == {"internship", "job"}


@pytest.mark.parametrize("posting", POSTINGS, ids=lambda p: p.id)
def test_each_posting_fits_the_opportunities_table(posting: Posting) -> None:
    row = Opportunity(**posting.row())
    assert row.title and row.organization and row.description
    assert set(posting.row()) <= set(Opportunity.__table__.columns.keys())


def test_at_least_40_labeled_pairs_pointing_at_known_profiles_and_postings() -> None:
    assert len(LABELS) >= 40
    posting_ids = {p.id for p in POSTINGS}
    for label in LABELS:
        assert label.profile_id in PROFILE_IDS
        assert label.posting_id in posting_ids
        assert label.reason.strip()
    pairs = [(label.profile_id, label.posting_id) for label in LABELS]
    assert len(set(pairs)) == len(pairs)


def test_every_profile_has_good_and_bad_fits_labeled() -> None:
    for profile_id in PROFILE_IDS:
        answers = {label.relevant for label in LABELS if label.profile_id == profile_id}
        assert answers == {True, False}, profile_id


def test_neither_answer_dominates() -> None:
    relevant = sum(label.relevant for label in LABELS)
    assert 0.35 <= relevant / len(LABELS) <= 0.65
