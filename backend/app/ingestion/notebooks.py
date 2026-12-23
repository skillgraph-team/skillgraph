"""Reads the code out of a Jupyter notebook (M18.2). Much of data students' code is there.

    notebook_code(text)   # NotebookCode(language="Python", source="import pandas...") or None

A notebook is a JSON file with code cells, text cells and the cells' outputs (tables,
images). Only the **source of the code cells** is kept, with a blank line between cells:
never an output or a text cell, which can hold anyone's data. Line numbers therefore don't
match those of the file on GitHub.

In a Python notebook, commands to Jupyter (`!pip install x`, `%matplotlib inline`) are taken
out, and so are whole cells in another language (`%%bash`): they aren't Python.

None: not a readable notebook, no code in it, or a language we don't read.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

from app.ingestion.languages import LANGUAGES

_NAMES = {name.lower(): name for name in LANGUAGES.values()} | {
    "ipython": "Python",
    "ir": "R",
    "csharp": "C#",
    "bash": "Shell",
    "pwsh": "PowerShell",
}
_PYTHON_KERNEL = re.compile(r"i?python\d?$")
_COMMAND = re.compile(r"\s*(?:!(?!=)|%{1,2}[A-Za-z]|\w[\w, ]*=\s*(?:!(?!=)|%[A-Za-z]))")
"""`!ls`, `%time f()`, `files = !ls`. Not the operator: `% name`, `!=`."""
_PYTHON_CELL = re.compile(r"%%(?:time|timeit|capture|prun)\b")


@dataclass(frozen=True)
class NotebookCode:
    language: str
    """GitHub's name for it."""
    source: str


def notebook_code(text: str) -> NotebookCode | None:
    try:
        notebook = json.loads(text)
    except (ValueError, RecursionError):  # not JSON, or nested absurdly deep
        return None
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        return None
    language = _language(notebook.get("metadata"))
    if language is None:
        return None
    cells = [_source(cell) for cell in notebook["cells"]]
    if language == "Python":
        cells = [_without_commands(cell) for cell in cells]
    source = "\n\n".join(cell.strip("\n") for cell in cells if cell.strip())
    # JSON can spell characters that PostgreSQL can't store: NUL and half a character.
    source = source.replace("\x00", "").encode("utf-8", errors="replace").decode("utf-8")
    return NotebookCode(language, source + "\n") if source else None


def _language(metadata: Any) -> str | None:
    if not isinstance(metadata, dict):
        return None
    for part, key in (
        ("language_info", "name"),
        ("kernelspec", "language"),
        ("kernelspec", "name"),
    ):
        info = metadata.get(part)
        name = info.get(key) if isinstance(info, dict) else None
        if isinstance(name, str) and name:
            name = name.lower()
            return "Python" if _PYTHON_KERNEL.match(name) else _NAMES.get(name)
    return None


def _source(cell: Any) -> str:
    """A code cell's text, saved as one string or as a list of lines. Otherwise empty."""
    if not isinstance(cell, dict) or cell.get("cell_type") != "code":
        return ""
    source = cell.get("source")
    if isinstance(source, list):
        return "".join(line for line in source if isinstance(line, str))
    return source if isinstance(source, str) else ""


def _without_commands(cell: str) -> str:
    if cell.lstrip().startswith("%%") and not _PYTHON_CELL.match(cell.lstrip()):
        return ""  # %%bash, %%html, %%sql...: another language
    kept = []
    continued = False  # the line before was a command ending with "\"
    for line in cell.split("\n"):
        command = continued or _COMMAND.match(line) is not None
        continued = command and line.rstrip().endswith("\\")
        if not command:
            kept.append(line)
    return "\n".join(kept)
