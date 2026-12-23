"""Recognizes files a tool wrote and nobody changed (M18.6): `ng new`, create-react-app,
Vite, Next.js, Vue, Laravel, Django, Spring Initializr, ASP.NET, Flutter, NestJS, Symfony,
Android Studio, Expo, Express's generator, Rails, `helm create`, `dbt init`, and the
configuration files that Prometheus and nginx come with.

`own_lines(source, code)`: for a file with the name of a starter file, how many of its lines
of code are *not* what the tool writes; None for any other file, or one with the same name
that is mostly the student's. `0` is a fact: every line
is the tool's, so the file shows no skill. The rules and the agents' guardrail both use
it. A few own lines are only information for the Evidence Agent.

It looks at one file at a time, never at the repo: a starter file left in a real app says
nothing about the student's other files, which still count.

`data/templates.txt` holds the starter files. Lines are compared without spaces and
without what is inside strings (the project's name is there), so a changed title is still
the tool's file. `__NAME__` stands for any name.
"""

import re
from functools import cache
from typing import NamedTuple

from app.skills.code_text import CodeText, read_code
from app.skills.taxonomy import DATA_DIR

_WORD = re.compile(r"\w")
_ANY_NAME = "__NAME__"
_NAMESPACE = re.compile(r"(?:package|namespace)\s+[\w.\\]+\s*;?")
_NOT_CODE = ('""', "<?php")
"""`"use strict"`, and PHP's first line."""


class _Template(NamedTuple):
    names: tuple[str, ...]
    lines: frozenset[str]
    patterns: tuple[re.Pattern[str], ...]


def _plain(line: str) -> str:
    """The line without spaces, one kind of quote, no `;` or `,` at the end."""
    text = re.sub(r"['`]", '"', "".join(line.split()))
    return text.rstrip(";,")


@cache
def _templates() -> tuple[_Template, ...]:
    content = (DATA_DIR / "templates.txt").read_text(encoding="utf-8")
    out = []
    for section in re.split(r"^=== ", content, flags=re.MULTILINE)[1:]:
        header, _, body = section.partition("\n")
        names = tuple(name.lower() for name in header.split())
        # Line by line: the versions following each other don't make one valid file.
        plain = {_plain(line) for line in _code_of(names[0], body)}
        out.append(
            _Template(
                names,
                frozenset(line for line in plain if _ANY_NAME not in line),
                tuple(
                    re.compile(re.escape(line).replace(_ANY_NAME, r"[\w.-]+"))
                    for line in plain
                    if _ANY_NAME in line
                ),
            )
        )
    return tuple(out)


def _code_of(name: str, body: str) -> list[str]:
    lines = body.split("\n")
    as_code = [read_code(name, line).code for line in lines]
    if name.endswith((".vue", ".svelte")):  # the lines of its script, too
        as_code += [read_code("script.ts", line).code for line in lines]
    return as_code


def _fits(path: str, wanted: str) -> bool:
    if "/" in wanted:
        return f"/{path}".endswith(f"/{wanted}")
    name = path.rsplit("/", 1)[-1]
    return name.endswith(wanted[1:]) if wanted.startswith("*") else name == wanted


def own_lines(source: CodeText, code: str) -> int | None:
    """`code`: the file's code without its imports."""
    path = source.path.lower()
    known = [t for t in _templates() if any(_fits(path, wanted) for wanted in t.names)]
    if not known:
        return None
    own = total = 0
    for line in code.split("\n"):
        plain = _plain(line)
        if not _WORD.search(plain) or plain in _NOT_CODE or _NAMESPACE.fullmatch(line.strip()):
            continue
        total += 1
        if not any(plain in t.lines or any(p.fullmatch(plain) for p in t.patterns) for t in known):
            own += 1
    return own if own * 2 <= total else None
