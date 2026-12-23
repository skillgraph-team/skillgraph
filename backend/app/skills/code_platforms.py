"""Frameworks and tools whose code has names of its own but no import that says so (M18.6):
Arduino, Unreal Engine, Ruby on Rails, WordPress, Active Directory, PHP's database functions,
C and C++ libraries, Node.js's own API. Jupyter: the notebook itself.

`_SIGNS` is a table: for these file endings, the file must match `needs` (None: nothing
more), and each match of `used` is a use.
"""

import re
from typing import NamedTuple

from app.skills.code_hits import Hit, hits_of, matches
from app.skills.code_text import CodeText

_C = (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".ino")
_JS = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts")


class _Sign(NamedTuple):
    skill_id: str
    endings: tuple[str, ...]
    needs: re.Pattern[str] | None
    used: re.Pattern[str]


def _including(header: str) -> re.Pattern[str]:
    """`#include <x.h>`: `"x.h"` could be the repo's own file."""
    return re.compile(rf"^[ \t]*#[ \t]*include[ \t]*<(?:{header})", re.MULTILINE)


_ARDUINO_CALL = re.compile(
    r"\b(?:pinMode|digitalWrite|digitalRead|analogWrite|analogRead|attachInterrupt"
    r"|Serial\.(?:begin|print|println|read|available))\("
)
_SKETCH = re.compile(r"\bvoid[ \t]+(?:setup|loop)[ \t]*\(")

_SIGNS = (
    _Sign("arduino", (".ino",), _SKETCH, _ARDUINO_CALL),
    _Sign("arduino", _C, _including(r"Arduino\.h"), _ARDUINO_CALL),
    _Sign(
        "unreal-engine",
        _C,
        None,
        re.compile(r"^[ \t]*(?:UCLASS|USTRUCT|UPROPERTY|UFUNCTION|GENERATED_BODY)\(", re.MULTILINE),
    ),
    _Sign("opencv", _C, _including("opencv"), re.compile(r"\bcv::\w+")),
    _Sign("sqlite", _C, _including(r"sqlite3\.h"), re.compile(r"\bsqlite3_\w+\(")),
    _Sign("postgresql", _C, _including(r"(?:postgresql/)?libpq-fe\.h"), re.compile(r"\bPQ\w+\(")),
    _Sign("mysql", _C, _including(r"(?:mysql/)?mysql\.h"), re.compile(r"\bmysql_\w+\(")),
    _Sign(
        "ruby-on-rails",
        (".rb",),
        None,
        re.compile(
            r"<[ \t]*(?:ApplicationRecord|ApplicationController|ActiveRecord::(?:Base|Migration)"
            r"|ActionController::\w+)\b|\bRails\.application\.routes\.draw\b"
        ),
    ),
    _Sign(
        "wordpress",
        (".php",),
        None,
        re.compile(
            r"\b(?:add_action|add_filter|add_shortcode|register_post_type|get_template_part"
            r"|register_activation_hook|wp_enqueue_(?:script|style))\([ \t]*[\"']"
        ),
    ),
    _Sign("mysql", (".php",), None, re.compile(r"\bmysqli_\w+\(|\bnew[ \t]+\\?mysqli\(")),
    _Sign(
        "postgresql",
        (".php",),
        None,
        re.compile(r"\bpg_(?:connect|query|query_params|prepare|execute|fetch_\w+)\("),
    ),
    _Sign(
        "windows-administration",
        (".ps1",),
        None,
        re.compile(
            r"\b(?:Get|New|Set|Add|Remove|Enable|Disable)-AD(?:User|Group|GroupMember|Computer"
            r"|OrganizationalUnit)\b|\bInstall-WindowsFeature\b",
            re.IGNORECASE,
        ),
    ),
    # Express runs on Node.js, but that is a guess from another skill (evidence model §3.3).
    _Sign(
        "node.js",
        _JS,
        None,
        re.compile(
            r"(?<![\w$.])(?:process\.(?:on|exit|argv|cwd|stdin|stdout|memoryUsage|nextTick)\b"
            r"|__dirname\b)"
        ),
    ),
)

_WORD_LINE = re.compile(r"^.*\w", re.MULTILINE)


def platforms_in(source: CodeText) -> list[Hit]:
    hits: list[Hit] = []
    for sign in _SIGNS:
        if source.suffix not in sign.endings:
            continue
        # `<x.h>` isn't a string, so it is still there in `code`.
        if sign.needs is None or sign.needs.search(source.code):
            hits += hits_of(sign.skill_id, matches(source, sign.used))
    if source.is_notebook:
        hits += hits_of("jupyter", matches(source, _WORD_LINE))
    return hits
