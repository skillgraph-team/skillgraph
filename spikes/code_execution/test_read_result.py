"""Tests for the spike's file comparison (no network).
Run: cd backend && uv run pytest ../spikes/code_execution"""

from read_result import changed_files

TEMPLATE = {"solution.py": "a", "tests/test_solution.py": "t", ".github/workflows/x.yml": "w"}


def test_only_the_solution_changed_is_fine() -> None:
    assert changed_files(TEMPLATE, TEMPLATE | {"solution.py": "b"}) == []


def test_edited_tests_are_caught() -> None:
    assert changed_files(TEMPLATE, TEMPLATE | {"tests/test_solution.py": "t2"}) == [
        "tests/test_solution.py"
    ]


def test_added_or_removed_files_are_caught() -> None:
    added = TEMPLATE | {"conftest.py": "c"}
    removed = {k: v for k, v in TEMPLATE.items() if k != ".github/workflows/x.yml"}
    assert changed_files(TEMPLATE, added) == ["conftest.py"]
    assert changed_files(TEMPLATE, removed) == [".github/workflows/x.yml"]
