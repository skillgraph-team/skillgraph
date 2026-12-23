"""Tests for reading the repo a user typed (M18.4)."""

import pytest

from app.ingestion.repo_name import repo_name


@pytest.mark.parametrize(
    ("typed", "name"),
    [
        ("team/shop", "team/shop"),
        ("  team/shop.js\n", "team/shop.js"),
        ("Team-1/_my.repo-2", "Team-1/_my.repo-2"),
        ("https://github.com/team/shop", "team/shop"),
        ("http://www.GitHub.com/team/shop/", "team/shop"),
        ("github.com/team/shop.git", "team/shop"),
        ("https://github.com/team/shop/tree/feature/x/src", "team/shop"),
        ("https://github.com/team/shop?tab=readme-ov-file#setup", "team/shop"),
    ],
)
def test_names_and_addresses(typed: str, name: str) -> None:
    assert repo_name(typed) == name


@pytest.mark.parametrize(
    "typed",
    [
        "",
        "shop",
        "../users",
        "team/..",
        "team/.",
        "team/.git",
        "team/shop/../..",
        "team/shop/contents",
        "team//shop",
        "/team/shop",
        "team/shop?x=1",
        "team/shop#x",
        "team%2Fshop",
        "team/shop%2F..%2F..",
        "team\\shop",
        "team/sh op",
        "team/shop\n/x",
        "te\u0430m/shop",  # a Cyrillic letter
        "team/caf\u00e9",
        "@team/shop",
        "user@github.com/team/shop",
        "https://user:pw@github.com/team/shop",
        "https://github.com@evil.example/team/shop",
        "https://evil.example/team/shop",
        "https://github.com.evil.example/team/shop",
        "https://api.github.com/repos/team/shop",
        "https://github.com:8080/team/shop",
        "https://github.com/team/shop/../../x/y",
        "ftp://github.com/team/shop",
        "git@github.com:team/shop.git",
        "-team/shop",
        "te--am/shop",
        "a" * 40 + "/shop",
        "team/" + "a" * 101,
        "https://github.com/team/shop/" + "a" * 100_000,
    ],
)
def test_everything_else_is_refused(typed: str) -> None:
    assert repo_name(typed) is None
