"""The task's tests. SkillGraph only counts a run where this file is unchanged."""

from solution import slugify


def test_lowercase_and_hyphens() -> None:
    assert slugify("Hello World") == "hello-world"


def test_punctuation_is_dropped() -> None:
    assert slugify("Hello, World!") == "hello-world"


def test_spaces_collapse() -> None:
    assert slugify("  many   spaces  ") == "many-spaces"


def test_digits_are_kept() -> None:
    assert slugify("Python 3 in 2026") == "python-3-in-2026"


def test_empty_text() -> None:
    assert slugify("") == ""
