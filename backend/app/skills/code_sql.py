"""Finds real SQL (M18.3): in `.sql` files, and in the strings of any language.

Two kinds of string only look like it:
- a string that stands alone (a Python docstring, or a query "commented out" with quotes);
- an object query (Hibernate's HQL, JPA's JPQL, Doctrine's DQL): it names classes, not
  tables. The string is an object query when it is given to `createQuery(...)`, `@NamedQuery`
  or Spring Data JPA's `@Query` (without `nativeQuery = true`), directly or through a variable.
"""

import re

from app.skills.code_hits import Hit, hits_of, matches
from app.skills.code_text import CodeText

_SQL_START = r"(?:SELECT|INSERT[ \t]+INTO|UPDATE|DELETE[ \t]+FROM|CREATE[ \t]+(?:OR[ \t]+REPLACE[ \t]+)?(?:TABLE|VIEW|INDEX|FUNCTION|PROCEDURE|TRIGGER)|ALTER[ \t]+TABLE)"  # noqa: E501
_SQL_FILE = re.compile(rf"^[ \t]*{_SQL_START}\b", re.MULTILINE | re.IGNORECASE)
_SQL_TEXT = re.compile(
    # After spaces and SQL comments. SELECT … FROM, INSERT INTO t, UPDATE t SET, …: a
    # keyword alone is an ordinary word.
    r"(?:\s|--[^\n]*\n){0,400}(?P<query>SELECT\s[^;]{1,1000}?\sFROM\s|INSERT\s+INTO\s+[\w\"`.]"
    r"|UPDATE\s+\S{1,100}\s+SET\s|DELETE\s+FROM\s+[\w\"`.]"
    r"|(?:CREATE|ALTER)\s+TABLE\s+[\w\"`.]|WITH\s+\w+\s+AS\s*\()",
    re.IGNORECASE,
)
_SQL_SIGNS = re.compile(r"\*|=|\bwhere\b|\bjoin\b|\bvalues\b|\bint\b|\bvarchar\b", re.IGNORECASE)

_CALL_NAME = re.compile(r"([A-Za-z_]\w*)[ \t]{0,20}$")
_OBJECT_CALLS = frozenset(
    {"createquery", "createselectionquery", "createmutationquery", "namedquery"}
)
_PASSED = re.compile(
    r"\bcreate(?:Selection|Mutation)?Query[ \t]{0,20}\(\s{0,50}\$?(\w+)", re.IGNORECASE
)
_ASSIGNED = re.compile(r"\$?(\w+)[ \t]{0,20}\.?=[ \t]{0,20}$")
_LOOK_BACK = 600


def is_sql(text: str) -> bool:
    """A string that is a query, not a sentence that starts like one."""
    found = _SQL_TEXT.match(text)
    if found is None:
        return False
    keyword = found.group("query").split(None, 1)[0]
    # "Select a file from the list" is a sentence: lowercase SQL needs another sign.
    return keyword.isupper() or (keyword.islower() and bool(_SQL_SIGNS.search(text)))


def sql_in(source: CodeText) -> list[Hit]:
    if source.suffix == ".sql":
        return hits_of("sql", matches(source, _SQL_FILE))
    lines = []
    passed: set[str] | None = None
    jpa = "springframework.data.jpa" in source.code
    for position, text in source.strings:
        found = _SQL_TEXT.match(text)
        if found is None or not is_sql(text):
            continue
        if passed is None:
            passed = {m.group(1) for m in _PASSED.finditer(source.code)}
        if _stands_alone(source, position) or _object_query(source, position, passed, jpa):
            continue
        lines.append(source.line_at(position + found.start("query")))
    return hits_of("sql", lines)


def _stands_alone(source: CodeText, position: int) -> bool:
    """Only Python writes such strings: nothing before on the line, and the code before
    doesn't wait for a value."""
    if source.suffix != ".py":
        return False
    before = source.code[max(0, position - _LOOK_BACK) : position].rstrip("\"'")
    line = before.rsplit("\n", 1)[-1]
    if line.strip(" \trRbBuUfF"):
        return False
    # The quotes at the end of `line` are gone, and so is the space before them.
    return not before[: len(before) - len(line)].rstrip().endswith(tuple("(,=[{+%\\"))


def _object_query(source: CodeText, position: int, passed: set[str], jpa: bool) -> bool:
    before = source.code[max(0, position - _LOOK_BACK) : position].rstrip("\"'`@$")
    assigned = _ASSIGNED.search(before[-100:])
    if assigned and assigned.group(1) in passed:
        return True
    depth = 0
    for i in range(len(before) - 1, -1, -1):  # back to the bracket this string is in
        if before[i] == ")":
            depth += 1
        elif before[i] == "(":
            if depth == 0:
                name = _CALL_NAME.search(before[max(0, i - 80) : i])
                call = name.group(1).lower() if name else ""
                if call == "query" and jpa:
                    return "nativeQuery" not in _annotation(source.code, position)
                return call in _OBJECT_CALLS
            depth -= 1
        elif before[i] in ";{}" and depth == 0:
            return False
    return False


def _annotation(code: str, position: int) -> str:
    """The code around a string of an annotation, as far as the next method."""
    start = code.rfind("@", max(0, position - _LOOK_BACK), position)
    end = code.find(";", position)
    return code[max(start, 0) : end if end >= 0 else position + _LOOK_BACK]
