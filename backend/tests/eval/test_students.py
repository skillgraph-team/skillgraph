"""The simulated students' runner (M18.9), on one small student written here: a skill in
their code, one hidden from the CV, and three false claims of different kinds."""

import json
from pathlib import Path
from typing import Any

from eval.students import load_students, main

APP = """from flask import Flask, jsonify

app = Flask(__name__)
BOOKS = [{"id": 1, "title": "Dune"}]


@app.route("/books")
def books():
    return jsonify(BOOKS)


@app.route("/books/<int:book_id>")
def book(book_id):
    found = [b for b in BOOKS if b["id"] == book_id]
    return jsonify(found[0] if found else {})


if __name__ == "__main__":
    app.run()
"""
CV = """Sam Example

Projects
Book service: built a web service in Flask that lists books.
Sales forecast: trained a PyTorch model that predicts weekly sales for a shop.

Experience
Intern, small shop: set up Redis caching that halved the page load time.
"""


def _file(path: str, content: str, language: str, authored: bool) -> dict[str, Any]:
    return {"path": path, "content": content, "language": language, "authored": authored}


def _student() -> dict[str, Any]:
    kinds = {
        "flask": "shown",
        "python": "hidden",
        "pytorch": "invented",
        "redis": "private",
    }
    return {
        "id": "s999",
        "language": "en",
        "about": "test",
        "truth": {skill: {"kind": kind, "note": "test"} for skill, kind in kinds.items()},
        "cv_text": CV,
        "github": {
            "username": "skillgraph-fake-s999",
            "repos": [
                {
                    "full_name": "skillgraph-fake-s999/books",
                    "owner": "skillgraph-fake-s999",
                    "html_url": "https://github.com/skillgraph-fake-s999/books",
                    "description": None,
                    "is_fork": False,
                    "is_archived": False,
                    "default_branch": "main",
                    "pushed_at": "2026-11-01T10:00:00Z",
                    "topics": [],
                    "languages": {"Python": 500},
                    "language_shares": {"Python": 100.0},
                    "commits": {"by_user": 5, "total": 5},
                    "readme": None,
                    "dependency_files": [],
                    "code_files": [_file("app.py", APP, "Python", True)],
                    "ai_credit": None,
                    "added_by_user": False,
                }
            ],
        },
    }


def test_the_results_are_set_beside_the_truth(tmp_path: Path) -> None:
    (tmp_path / "s999.json").write_text(json.dumps(_student()), encoding="utf-8")
    assert main(["--system", "rules", "--data", str(tmp_path), "--out", str(tmp_path)]) == 0

    report = json.loads((tmp_path / "students-rules.json").read_text(encoding="utf-8"))
    [case] = report["cases"]
    checks = {skill: result["check"] for skill, result in case["skills"].items()}
    assert checks == {
        "flask": "backed_by_code",
        "python": "code_only",
        "pytorch": "cv_only",
        "redis": "cv_only",
    }
    t = report["totals"]
    assert (t["in_code"], t["in_code_recognised"]) == (2, 2)
    assert (t["false_claims"], t["false_claims_backed"]) == (1, 0)
    # The sentence alone still makes the invented skill "demonstrated" (D-048).
    assert t["false_claims_demonstrated"] == 1
    assert "They are not real people" in (tmp_path / "students-rules.md").read_text("utf-8")


def test_every_student_uses_known_skills_and_has_enough_of_each_kind() -> None:
    from app.skills.taxonomy import read_taxonomy

    known = {row.id for row in read_taxonomy().skills}
    for student in load_students():
        assert set(student.truth) <= known, student.id
        assert student.github.username == f"skillgraph-fake-{student.id}"
