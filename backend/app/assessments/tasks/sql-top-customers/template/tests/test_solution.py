"""The task's tests: run solution.sql on a small SQLite database. SkillGraph only counts a
run where this file is unchanged."""

import sqlite3
from pathlib import Path

QUERY = (Path(__file__).resolve().parents[1] / "solution.sql").read_text(encoding="utf-8")


def run(rows: list[tuple[int, str, list[float]]]) -> list[tuple]:
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, amount REAL)")
    for customer_id, name, amounts in rows:
        db.execute("INSERT INTO customers VALUES (?, ?)", (customer_id, name))
        for amount in amounts:
            db.execute(
                "INSERT INTO orders (customer_id, amount) VALUES (?, ?)", (customer_id, amount)
            )
    return db.execute(QUERY).fetchall()


def test_name_and_total() -> None:
    assert run([(1, "Amel", [10, 5])]) == [("Amel", 15)]


def test_biggest_total_first() -> None:
    assert run([(1, "Amel", [10]), (2, "Bilal", [30])]) == [("Bilal", 30), ("Amel", 10)]


def test_only_the_top_three() -> None:
    rows = [(i, f"C{i}", [i * 10]) for i in range(1, 6)]
    assert run(rows) == [("C5", 50), ("C4", 40), ("C3", 30)]


def test_customers_without_orders_are_left_out() -> None:
    assert run([(1, "Amel", [10]), (2, "Bilal", [])]) == [("Amel", 10)]


def test_equal_totals_by_name() -> None:
    assert run([(1, "Zoé", [20]), (2, "Amel", [20])]) == [("Amel", 20), ("Zoé", 20)]
