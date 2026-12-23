"""Tests for the check with real people (M18.6, eval/people.py), on a made-up CV and a fake
GitHub account: the sheet, reading it back as people really save it, and the totals, which
must hold nothing about any person.
"""

import shutil
from pathlib import Path

import pytest

from eval import people
from eval.people_sheet import MISSING, SheetError, SheetRow, read_sheet, write_sheet
from tests.fixtures.github.fake_github import FakeGitHub

CV = Path(__file__).resolve().parents[1] / "fixtures" / "cv" / "cv_en.pdf"


def row(skill: str, says: str = "demonstrated (high)", **answers: str) -> SheetRow:
    return SheetRow(skill=skill, skillgraph_says=says, basis="b", **answers)  # type: ignore[arg-type]


@pytest.fixture
def sheet(tmp_path: Path) -> Path:
    client = FakeGitHub().client(tmp_path / "cache")
    return people.make_sheet(
        code="p1", cv=CV, username="test-student", client=client, max_repos=20, folder=tmp_path
    )


# --- making a sheet ------------------------------------------------------------------------------


def test_the_sheet_lists_each_skill_with_its_status_and_basis(sheet: Path) -> None:
    rows = read_sheet(sheet)
    python = next(r for r in rows if r.skill == "Python")
    assert python.skillgraph_says == "demonstrated (high)"
    assert "GitHub: Python" in python.basis
    assert python.right == python.explain == ""
    assert sum(r.skillgraph_says == MISSING for r in rows) == people.BLANK_ROWS


def test_a_skill_supported_by_code_is_marked(sheet: Path) -> None:
    rows = read_sheet(sheet)
    assert {r.in_code for r in rows if r.skillgraph_says != MISSING} == {"yes", "no"}


def test_a_team_repo_can_be_added(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.add_team_repo()
    path = people.make_sheet(
        code="p1", cv=CV, username="test-student", client=fake.client(tmp_path / "cache"),
        max_repos=20, folder=tmp_path, team_repos=["team/shop", "team/shop"],
    )  # fmt: skip
    assert any("shop" in r.basis for r in read_sheet(path))


def test_a_filled_in_sheet_is_never_overwritten(sheet: Path, tmp_path: Path) -> None:
    client = FakeGitHub().client(tmp_path / "cache")
    with pytest.raises(SheetError, match="already exists"):
        people.make_sheet(
            code="p1", cv=CV, username="test-student", client=client, max_repos=20, folder=tmp_path
        )


@pytest.mark.parametrize("code", ["test-student", "../x", "", "Ann Lee"])
def test_the_code_must_not_say_who_it_is(code: str, tmp_path: Path) -> None:
    client = FakeGitHub().client(tmp_path / "cache")
    with pytest.raises(SheetError):
        people.make_sheet(
            code=code, cv=CV, username="test-student", client=client, max_repos=20, folder=tmp_path
        )


# --- reading it back -----------------------------------------------------------------------------


def test_a_sheet_saved_by_a_french_excel_is_read(tmp_path: Path) -> None:
    path = tmp_path / "p2.csv"
    write_sheet(path, [row("Réseaux", right="yes", explain="no", in_code="yes")])
    text = path.read_text(encoding="utf-8-sig").replace(",", ";")
    text = text.replace(";yes;no", ";Oui;non")
    path.write_bytes(text.encode("cp1252"))
    [back] = read_sheet(path)
    assert (back.skill, back.right, back.explain) == ("Réseaux", "yes", "no")


def test_an_answer_that_is_not_understood_names_its_line(tmp_path: Path) -> None:
    path = tmp_path / "p2.csv"
    write_sheet(path, [row("Python", right="yes"), row("Java", right="no")])
    path.write_text(path.read_text(encoding="utf-8-sig").replace(",no", ",dunno"), encoding="utf-8")
    with pytest.raises(SheetError, match="line 3"):
        read_sheet(path)


# --- the totals ----------------------------------------------------------------------------------


def test_the_totals() -> None:
    filled = [
        [
            row("Python", right="yes", explain="yes", in_code="yes"),
            row("Docker", right="partly", explain="no", in_code="yes"),
            row("Redis", "claimed (medium)", right="no", explain="no"),
            row("Kafka", "unverified (low)"),
            row("Rust", MISSING),
            row("", MISSING),
        ]
    ]
    t = people.totals(filled)
    assert (t.people, t.skills, t.answered, t.missing) == (1, 4, 3, 1)
    assert (t.right.yes, t.right.partly, t.right.no) == (1, 1, 1)
    assert t.by_status["demonstrated"].yes == 1 and t.by_status["claimed"].no == 1
    assert (t.code_asked, t.code_not_explained) == (2, 1)


def test_the_results_file_holds_only_totals(sheet: Path, tmp_path: Path) -> None:
    rows = read_sheet(sheet)
    write_sheet(sheet, [r.model_copy(update={"right": "yes", "explain": "no"}) for r in rows])
    out = tmp_path / "out"
    score = ["score", "--folder", str(tmp_path), "--out", str(out)]
    assert people.main(score) == 1  # one person's totals are that person's answers
    assert not out.exists()
    for code in ("p2", "p3"):
        shutil.copy(sheet, tmp_path / f"{code}.csv")
    assert people.main(score) == 0
    text = (out / "people.md").read_text(encoding="utf-8")
    assert "3 people" in text
    for private in ("test-student", "p1", "Python", *(r.skill for r in rows if r.skill)):
        assert private not in text


def test_nothing_to_score_writes_nothing(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert people.main(["score", "--folder", str(tmp_path / "none"), "--out", str(out)]) == 1
    assert not out.exists()


def test_the_sheets_folder_is_the_private_one() -> None:
    assert people.PEOPLE_DIR.parts[-3:] == ("data", "private", "people")
