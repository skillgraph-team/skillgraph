"""Tests for "your next commit" (M19.1, docs/design/next-commit.md): which change is picked,
in which repository, and how many internships it helps with. No database, no network.

The last part does each change of the list on a made-up repository and checks that the
finder and the rules then count it: SkillGraph must recognise what it suggests.
"""

from datetime import date
from typing import Any

import pytest

from app.ingestion.github_repos import CodeFile, Commits, RepoInfo
from app.skills.index import SkillIndex
from app.skills.judge import judge
from app.skills.next_commit import (
    NextCommit,
    PostingGaps,
    StudentRepo,
    may_change,
    next_commit,
    read_changes,
)
from app.skills.posting_match import parents_of
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy

TODAY = date(2026, 12, 31)
PARENTS = parents_of((r.child_id, r.parent_id) for r in read_taxonomy().relations)


def repo(name: str = "me/booking-api", **fields: Any) -> StudentRepo:
    values: dict[str, Any] = {
        "source_id": name,
        "language_shares": {"Python": 90.0},
        "skills": frozenset({"python", "fastapi", "rest-api"}),
        "owned": True,
        "weight": 0.5,
    }
    return StudentRepo(**(values | fields))


def posting(id: str, required: str = "", nice: str = "") -> PostingGaps:
    return PostingGaps(
        posting_id=id, required=frozenset(required.split()), nice=frozenset(nice.split())
    )


def pick(
    repos: list[StudentRepo], postings: list[PostingGaps], skip: frozenset[str] = frozenset()
) -> NextCommit | None:
    return next_commit(repos, postings, skip=skip, parents=PARENTS)


# --- which change --------------------------------------------------------------------------


def test_it_names_the_change_the_repo_and_the_internships() -> None:
    found = pick([repo()], [posting("a", "docker"), posting("b", nice="docker"), posting("c")])
    assert found == NextCommit(
        change="docker",
        skill_id="docker",
        source_id="me/booking-api",
        posting_ids=["a", "b"],
        required=1,
    )


def test_a_change_required_more_often_wins_over_one_named_more_often() -> None:
    postings = [posting("a", "docker"), posting("b", nice="ci-cd"), posting("c", nice="ci-cd")]
    found = pick([repo()], postings)
    assert found and found.change == "docker"


def test_a_change_covers_the_broader_skills_a_posting_asks_for() -> None:
    found = pick([repo()], [posting("a", "unit-testing"), posting("b", "testing")])
    assert found and (found.skill_id, found.posting_ids) == ("pytest", ["a", "b"])


def test_a_posting_counts_once_even_when_two_of_its_gaps_close() -> None:
    found = pick([repo()], [posting("a", "pytest unit-testing", nice="testing")])
    assert found and (found.posting_ids, found.required) == (["a"], 1)


def test_the_internships_that_require_it_come_first() -> None:
    found = pick([repo()], [posting("a", nice="docker"), posting("b", "docker")])
    assert found and found.posting_ids == ["b", "a"]


def test_a_skill_to_leave_out_is_never_suggested() -> None:
    assert pick([repo()], [posting("a", "docker")], skip=frozenset({"docker"})) is None


def test_nothing_when_no_change_closes_a_gap() -> None:
    assert pick([repo()], [posting("a", "communication")]) is None
    assert pick([repo()], []) is None
    assert pick([], [posting("a", "docker")]) is None


# --- which repository ----------------------------------------------------------------------


def test_never_a_repo_that_already_has_the_change() -> None:
    has_it = repo("me/a", skills=frozenset({"python", "docker"}), weight=0.9)
    assert pick([has_it], [posting("a", "docker")]) is None
    found = pick([has_it, repo("me/b", weight=0.1)], [posting("a", "docker")])
    assert found and found.source_id == "me/b"


def test_the_language_must_be_a_main_one_of_the_repo() -> None:
    little = repo(language_shares={"C": 88.0, "Python": 12.0}, skills=frozenset({"c", "python"}))
    assert pick([little], [posting("a", "docker")]) is None


def test_a_change_that_needs_a_framework_only_fits_a_repo_with_one() -> None:
    script = repo(skills=frozenset({"python"}))
    assert pick([script], [posting("a", "rest-api")]) is None
    server = repo(skills=frozenset({"python", "flask"}))
    found = pick([server], [posting("a", "rest-api")])
    assert found and found.change == "rest_api"


def test_the_students_own_repo_comes_before_a_heavier_team_repo() -> None:
    team = repo("team/shop", owned=False, weight=1.0)
    own = [repo("me/small", weight=0.1), repo("me/big", weight=0.6)]
    found = pick([team, *own], [posting("a", "docker")])
    assert found and found.source_id == "me/big"


def info(**fields: Any) -> RepoInfo:
    values: dict[str, Any] = {
        "full_name": "me/booking-api",
        "owner": "me",
        "html_url": "https://github.com/me/booking-api",
        "description": None,
        "is_fork": False,
        "is_archived": False,
        "default_branch": "main",
        "pushed_at": "2026-12-01T10:00:00Z",
        "topics": [],
        "languages": {"Python": 5000},
        "language_shares": {"Python": 100.0},
        "commits": Commits(by_user=5, total=5),
        "unread_languages": [],
    }
    return RepoInfo(**(values | fields))


def test_no_change_to_a_fork_an_archived_repo_or_one_without_the_students_commits() -> None:
    assert may_change(info())
    assert may_change(info(commits=Commits(by_user=0, total=0)))  # GitHub can't say
    assert not may_change(info(is_fork=True))
    assert not may_change(info(is_archived=True))
    assert not may_change(info(commits=Commits(by_user=0, total=9)))


# --- the list of changes -------------------------------------------------------------------


def test_the_list_only_names_skills_that_exist() -> None:
    known = {s.id for s in read_taxonomy().skills}
    for change in read_changes():
        assert {change.skill_id, *change.needs, *change.already} <= known, change
        assert change.skill_id in change.already, change
        assert change.languages, change


# One file per change, as a student would commit it: small, but real.
DONE: dict[str, tuple[str, str | None, str]] = {
    "pytest": (
        "tests/test_prices.py",
        "Python",
        """from app.prices import total, with_tax


def test_total_adds_every_line():
    lines = [{"price": 3, "quantity": 2}, {"price": 4, "quantity": 1}]
    assert total(lines) == 10


def test_total_of_an_empty_order():
    assert total([]) == 0


def test_tax_is_rounded():
    assert with_tax(10) == 11.9
""",
    ),
    "jest": (
        "src/prices.test.js",
        "JavaScript",
        """import { jest } from "@jest/globals";
import { total, checkout } from "./prices";

test("adds every line", () => {
  const lines = [{ price: 3, quantity: 2 }, { price: 4, quantity: 1 }];
  expect(total(lines)).toBe(10);
});

test("pays once", () => {
  const pay = jest.fn();
  checkout([], pay);
  expect(pay).toHaveBeenCalledTimes(1);
});
""",
    ),
    "junit": (
        "src/test/java/shop/PricesTest.java",
        "Java",
        """package shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PricesTest {
    @Test
    void addsEveryLine() {
        Prices prices = new Prices();
        prices.add(3, 2);
        assertEquals(6, prices.total());
    }

    @Test
    void anEmptyOrderIsFree() {
        assertEquals(0, new Prices().total());
    }
}
""",
    ),
    "github-actions": (
        ".github/workflows/tests.yml",
        None,
        """name: tests
on: [push, pull_request]
jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - run: pytest
""",
    ),
    "docker": (
        "Dockerfile",
        None,
        """FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0"]
""",
    ),
    "sql": (
        "app/orders.py",
        "Python",
        """import sqlite3


def open_orders(path, customer_id):
    connection = sqlite3.connect(path)
    query = "SELECT id, total FROM orders WHERE customer_id = ? AND paid = 0"
    rows = connection.execute(query, (customer_id,)).fetchall()
    return [{"id": row[0], "total": row[1]} for row in rows]


def add_order(path, customer_id, total):
    connection = sqlite3.connect(path)
    query = "INSERT INTO orders (customer_id, total) VALUES (?, ?)"
    connection.execute(query, (customer_id, total))
    connection.commit()
""",
    ),
    "rest-api": (
        "app/routes.py",
        "Python",
        """from fastapi import APIRouter, HTTPException

from app.store import bookings

router = APIRouter()


@router.get("/bookings/{booking_id}")
def read_booking(booking_id: int):
    if booking_id not in bookings:
        raise HTTPException(404)
    return bookings[booking_id]


@router.delete("/bookings/{booking_id}")
def cancel_booking(booking_id: int):
    bookings.pop(booking_id, None)
""",
    ),
    "typescript": (
        "src/prices.ts",
        "TypeScript",
        """export interface Line {
  price: number;
  quantity: number;
}

export function total(lines: Line[]): number {
  let sum = 0;
  for (const line of lines) {
    sum += line.price * line.quantity;
  }
  return sum;
}
""",
    ),
}


def test_every_change_has_an_example() -> None:
    assert set(DONE) == {change.skill_id for change in read_changes()}


@pytest.mark.parametrize("skill_id", sorted(DONE))
def test_once_done_the_change_is_recognised_and_closes_the_gap(skill_id: str) -> None:
    path, language, content = DONE[skill_id]
    done = info(
        languages={language or "Python": 5000},
        language_shares={language or "Python": 100.0},
        code_files=[CodeFile(path=path, content=content, language=language, authored=True)],
    )
    findings = find_in_repo(
        done, SkillIndex.from_csv(), github_username="me", today=TODAY
    )  # what a refresh of GitHub gives
    links = []
    for number, finding in enumerate(findings):
        if finding.type == "repo_code" and skill_id in finding.skill_ids:
            judged = judge(finding.type, finding.quote, finding.location)
            links.append(
                Link(
                    evidence_id=str(number),
                    source_id="repo",
                    type=finding.type,
                    judgement=judged.judgement,
                    reason_code=judged.reason_code,
                    location=finding.location,
                )
            )
    result = compute(links)
    assert (result.status, result.confidence) == ("demonstrated", "medium")
