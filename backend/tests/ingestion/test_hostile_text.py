"""Text from strangers' repos can't keep the import busy (M18.4). Each reader gets 100 KB made
to be slow for a careless regular expression, and must be done in a moment."""

import json
import time
from collections.abc import Callable
from pathlib import PurePosixPath

import pytest

from app.ingestion.ai_credits import credited_tools
from app.ingestion.code_files import choose_code_files, looks_generated
from app.ingestion.config_files import config_kind
from app.ingestion.language import detect_language
from app.ingestion.notebooks import notebook_code
from app.ingestion.repo_name import repo_name

SIZE = 100_000
MAX_PATH = 4_096
"""The longest path Git handles."""
MAX_SECONDS = 0.5
"""Really under 0.1; more here for a busy computer. The slow ones took minutes."""
PIECES = (
    *(
        "\n",
        "-\n",
        "\t\n",
        "\\\n",
        " ",
        "\t",
        " \t",
        "a",
        "a ",
        "a, ",
        "a=",
        "= ",
        "%",
        "!",
        "-",
        "_",
    ),
    *("made with\n", "made with ", "co-authored-by:", "co-authored-by: a\n", "claude ", "auto "),
    *("generated ", "aA", "a.", "application-a.", "http://", "{", "["),
)


def _notebook(code: str) -> object:
    cells = [{"cell_type": "code", "source": code}]
    return notebook_code(
        json.dumps({"metadata": {"kernelspec": {"name": "python3"}}, "cells": cells})
    )


READERS: dict[str, Callable[[str], object]] = {
    "commit message": credited_tools,
    "notebook cell": _notebook,
    "notebook file": notebook_code,
    "code file": looks_generated,
    "readme": detect_language,
    "repo name": repo_name,
    "path": lambda s: choose_code_files(
        [{"path": s[:MAX_PATH] + ".py", "type": "blob", "size": 900}], {}
    ),
    "configuration path": lambda s: config_kind(PurePosixPath(s[:MAX_PATH] + ".yml"), frozenset()),
}


@pytest.mark.parametrize("reader", READERS)
def test_hostile_text_is_read_in_a_moment(reader: str) -> None:
    for piece in PIECES:
        text = (piece * SIZE)[:SIZE]
        start = time.perf_counter()
        READERS[reader](text)
        assert time.perf_counter() - start < MAX_SECONDS, repr(piece)
