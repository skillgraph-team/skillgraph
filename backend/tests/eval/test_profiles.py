"""Checks the made-up test profiles in eval/data/profiles/ (M1.5).

They are the inputs every system is evaluated on, so they must load, cover the mix the
slice asks for, and contain nothing that looks like a real person's contact details.
"""

import re
import subprocess
from pathlib import Path

import pytest

from app.ingestion.github_repos import language_shares
from eval.profiles import FAKE_GITHUB_PREFIX, PROFILES_DIR, TestProfile, load_profiles

PROFILES = load_profiles()

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?(?:\d[\s.-]?){9,}")
URL = re.compile(r"https?://|www\.|linkedin|github\.com", re.IGNORECASE)


def test_at_least_15_profiles_with_unique_ids_matching_their_file_names() -> None:
    assert len(PROFILES) >= 15
    files = sorted(p.stem for p in PROFILES_DIR.glob("*.json"))
    assert sorted(p.id for p in PROFILES) == files


def test_languages_are_english_and_french_with_at_least_five_french() -> None:
    # D-030: CVs are en or fr only; the slice's "3 in Arabic" and mixed-language
    # profiles are dropped (T-231).
    languages = [p.language for p in PROFILES]
    assert set(languages) == {"en", "fr"}
    assert languages.count("fr") >= 5


def test_the_set_mixes_levels_and_amounts_of_evidence() -> None:
    assert len({p.level for p in PROFILES}) >= 4
    assert {p.evidence for p in PROFILES} == {"cv_only", "cv_and_some_github", "cv_and_rich_github"}
    assert len({p.focus for p in PROFILES}) >= 10


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.id)
def test_cv_has_no_contact_details(profile: TestProfile) -> None:
    assert not EMAIL.search(profile.cv_text)
    assert not PHONE.search(profile.cv_text)
    assert not URL.search(profile.cv_text)


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.id)
def test_github_is_a_made_up_account_whose_repos_are_consistent(profile: TestProfile) -> None:
    if profile.github is None:
        assert profile.evidence == "cv_only"
        return
    username = profile.github.username
    assert username == f"{FAKE_GITHUB_PREFIX}{profile.id}"
    assert profile.github.repos
    for repo in profile.github.repos:
        # fetch_repos only lists repos the user owns (forks included), so do we.
        assert repo.owner == username
        assert repo.full_name.startswith(f"{username}/")
        assert repo.html_url == f"https://github.com/{repo.full_name}"
        assert repo.language_shares == language_shares(repo.languages)
        if repo.is_fork:
            # The import skips a fork's details (M3.6).
            assert repo.commits is None and repo.readme is None and not repo.dependency_files


def test_real_profiles_folder_is_ignored_by_git() -> None:
    # D-013: real, consented profiles live in eval/data/private/, never committed.
    private = Path("eval/data/private/profiles/p99.json")
    result = subprocess.run(
        ["git", "check-ignore", "-q", str(private)], cwd=Path(__file__).parents[2], check=False
    )
    assert result.returncode == 0
