"""Tests for reading the code out of a Jupyter notebook (M18.2)."""

import json
from typing import Any

import pytest

from app.ingestion.notebooks import notebook_code

PYTHON = {"language_info": {"name": "python"}}


def cell(source: Any, kind: str = "code") -> dict[str, Any]:
    return {"cell_type": kind, "source": source, "outputs": [{"text": "SECRET OUTPUT"}]}


def read(*cells: Any, metadata: Any = PYTHON) -> str | None:
    found = notebook_code(json.dumps({"metadata": metadata, "cells": list(cells)}))
    return found.source if found else None


def test_only_the_code_cells_joined_by_a_blank_line() -> None:
    source = read(
        cell("# My report about someone", "markdown"),
        cell(["import pandas as pd\n", "df = pd.read_csv('a.csv')"]),
        cell(""),
        cell("df.plot()\n"),
    )

    assert source == "import pandas as pd\ndf = pd.read_csv('a.csv')\n\ndf.plot()\n"


@pytest.mark.parametrize(
    ("metadata", "language"),
    [
        ({"kernelspec": {"name": "python3", "display_name": "Python 3"}}, "Python"),
        ({"language_info": {"name": "R"}}, "R"),
        ({"kernelspec": {"name": "ir"}}, "R"),
        ({"language_info": {"name": "scala"}}, "Scala"),
        ({"language_info": {"name": "brainfuck"}}, None),
        ({}, None),
        (None, None),
        ({"kernelspec": "python3"}, None),
    ],
)
def test_language_comes_from_the_kernel(metadata: Any, language: str | None) -> None:
    found = notebook_code(json.dumps({"metadata": metadata, "cells": [cell("x")]}))

    assert (found.language if found else None) == language


def test_jupyter_commands_are_taken_out_of_python() -> None:
    source = read(
        cell("%matplotlib inline\n!pip install \\\n  torch\nfiles = !ls\nimport numpy\n"),
        cell("%%bash\ncurl example.com"),
        cell("%%time\nmodel.fit(x)"),
        cell("ok = a != b\nrest = (total\n    % size)"),
    )

    assert source == "import numpy\n\nmodel.fit(x)\n\nok = a != b\nrest = (total\n    % size)\n"


def test_an_r_pipe_is_not_a_command() -> None:
    code = "data %>%\n%>% filter(x)"
    assert read(cell(code), metadata={"kernelspec": {"name": "ir"}}) == code + "\n"


@pytest.mark.parametrize(
    "text",
    ["", "not json", "[]", "{}", '{"cells": 3}', '{"cells": [], "metadata"', "[" * 200_000],
)
def test_broken_notebooks_are_none(text: str) -> None:
    assert notebook_code(text) is None


def test_odd_cells_are_ignored_and_no_code_is_none() -> None:
    assert read(3, None, cell(None), cell([1, "x = 1"]), {"cell_type": "code"}) == "x = 1\n"
    assert read(cell("# Title", "markdown")) is None


def test_characters_postgresql_cannot_store() -> None:
    text = '{"metadata": {"language_info": {"name": "python"}}, "cells": '
    text += '[{"cell_type": "code", "source": "a = \'\\u0000\\ud800\'"}]}'
    found = notebook_code(text)

    assert found is not None and found.source == "a = '?'\n"
