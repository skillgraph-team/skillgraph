"""The check sheet a real person fills in (M18.6, eval/people.py): one CSV row per skill.

Read back as people really save it: Excel in French writes `;` between the columns and may
not keep UTF-8, and answers come in English or French, in any case. An answer that can't
be understood is an error naming its line, never a silent guess; an empty one is fine.
"""

import csv
import io
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

Answer = Literal["", "yes", "no", "partly"]
MISSING = "missing"
"""In `skillgraph_says`: a row for a skill the person has and SkillGraph didn't find."""

_HEADERS = {
    "skill": "skill",
    "skillgraph_says": "what SkillGraph says",
    "basis": "basis",
    "in_code": "shown in your code",
    "right": "right? (yes / no / partly)",
    "explain": "could you explain it to an interviewer? (yes / no)",
}
_ANSWERS: dict[str, Answer] = {
    "": "",
    **dict.fromkeys(("yes", "y", "oui", "o"), "yes"),
    **dict.fromkeys(("no", "n", "non"), "no"),
    **dict.fromkeys(("partly", "partially", "partial", "partiellement", "en partie"), "partly"),
}


class SheetError(Exception):
    """Something the person running the command has to fix; the message says what."""


class SheetRow(BaseModel):
    skill: str
    skillgraph_says: str
    """`demonstrated (high)`, or MISSING."""
    basis: str = ""
    in_code: Literal["", "yes", "no"] = ""
    """Does a code file support the skill (`repo_code`)?"""
    right: Answer = ""
    explain: Literal["", "yes", "no"] = ""


def write_sheet(path: Path, rows: list[SheetRow]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # the mark Excel needs
        writer = csv.DictWriter(f, _HEADERS)
        writer.writerow(_HEADERS)
        writer.writerows(row.model_dump() for row in rows)


def read_sheet(path: Path) -> list[SheetRow]:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    header = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count)
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    if missing := set(_HEADERS.values()) - set(reader.fieldnames or ()):
        raise SheetError(f"{path.name}: columns not found: {sorted(missing)}")
    rows = []
    for cells in reader:
        row = {field: (cells[title] or "").strip() for field, title in _HEADERS.items()}
        where = f"{path.name}, line {reader.line_num}"
        row["right"] = _answer(row["right"], where)
        row["explain"] = _answer(row["explain"], where)
        if row["explain"] == "partly":
            raise SheetError(f"{where}: the last column takes only yes or no")
        rows.append(SheetRow.model_validate(row))
    return rows


def _answer(text: str, where: str) -> Answer:
    answer = _ANSWERS.get(text.lower().rstrip(". "))
    if answer is None:
        raise SheetError(f"{where}: answer not understood (use yes, no or partly)")
    return answer
