"""Skills a file shows without importing them (M18.3): tests, components and page styles here,
together with configuration files (code_configs.py), SQL (code_sql.py), platforms
(code_platforms.py) and connection strings (code_connections.py). REST routes are in
code_routes.py, databases and cloud services named in a call in code_services.py.

Each check needs clear signs of use, not just a file name: a Dockerfile must have a `FROM`
and other instructions.
`signals_in(source, imported, repo)` returns `Hit`s: the skill, how many times it's used,
and the lines that show it, the best ones first.
"""

import re

from app.skills.code_configs import configs_in
from app.skills.code_connections import connections_in
from app.skills.code_hits import Hit, RepoFacts, hits_of, matches
from app.skills.code_platforms import platforms_in
from app.skills.code_sql import sql_in
from app.skills.code_text import CodeText


def signals_in(source: CodeText, imported: set[str], repo: RepoFacts) -> list[Hit]:
    """`imported`: the skills of the packages this file imports."""
    hits = [
        *configs_in(source),
        *sql_in(source),
        *platforms_in(source),
        *connections_in(source),
        *_tests(source, imported, repo),
        *_pages(source, repo),
    ]
    return [hit for hit in hits if hit.lines]


# --- tests ------------------------------------------------------------------------------------

_PY_TEST = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+test_\w+", re.MULTILINE)
_PY_ASSERT = re.compile(r"^[ \t]*(?:assert\b|self\.assert|with[ \t]+pytest\.raises)", re.MULTILINE)
_JS_TEST = re.compile(r"^[ \t]*(?:it|test)(?:\.each)?\(", re.MULTILINE)
_JS_EXPECT = re.compile(r"^[ \t]*expect\(", re.MULTILINE)
_JEST = re.compile(r"\bjest\.\w+\(")
_CYPRESS = re.compile(r"\bcy\.\w+\(")
_RSPEC = re.compile(r"^[ \t]*it[ \t]+[\"']", re.MULTILINE)


def _tests(source: CodeText, imported: set[str], repo: RepoFacts) -> list[Hit]:
    code = source.code
    if source.suffix == ".py":
        if not (source.name.startswith("test_") or source.name.endswith("_test.py")):
            return []
        tests = matches(source, _PY_TEST) if _PY_ASSERT.search(code) else []
        plain = "unit-testing" not in imported  # no unittest: a runner like pytest finds them
        return hits_of("pytest unit-testing" if plain else "unit-testing", tests)
    if source.suffix in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
        cypress = matches(source, _CYPRESS)
        if cypress:
            return hits_of("cypress", cypress)
        tests = matches(source, _JS_TEST) if "expect(" in code else []
        if not tests or "playwright" in imported:
            return []
        jest = bool(_JEST.search(code)) or repo.jest
        hits = hits_of("jest unit-testing" if jest else "unit-testing", tests)
        # A test's title is hidden (code_shown.py); what it checks is a better quote.
        return [Hit(h.skill_id, h.uses, h.lines + matches(source, _JS_EXPECT)) for h in hits]
    if source.name.endswith("_spec.rb"):
        return hits_of("unit-testing", matches(source, _RSPEC) if "expect" in code else [])
    return []


# --- pages and components ----------------------------------------------------------------------

_JSX = re.compile(r"(?:^|[\s({>?:&])<[A-Za-z][\w.]*(?=[\s/>])", re.MULTILINE)
_JQUERY = re.compile(r"(?<![\w$.])(?:\$|jQuery)\([ \t]*(?:document\b|[\"'`])")
_JQUERY_MORE = re.compile(r"(?<![\w$.])\$(?:\.(?:ajax|get|post|getJSON|each)\(|\(this\))")
"""Clear only next to the others."""
_OWN_DOLLAR = re.compile(r"(?:\$[ \t]*=[^=]|function[ \t]+\$[ \t]*\()")
_BOOTSTRAP_CLASS = re.compile(
    r"class(?:Name)?=\"[^\"\n]{0,200}\b"
    r"(?:btn btn-|navbar-|col-(?:sm|md|lg|xl)-\d|form-control|card-body)"
)


_CLASSES = re.compile(r"\bclass(?:Name)?=\{?([\"'`])")
_MARKUP_FILES = (".jsx", ".tsx", ".vue", ".svelte", ".html", ".htm", ".php")
_UTILITY = re.compile(
    r"(?:[a-z-]+:)*-?(?:flex|grid|hidden|(?:flex|grid|items|justify|gap|space|text|bg|border|rounded"
    r"|shadow|font|leading|tracking|ring|max-w|min-h|[pm][xytrbl]?|w|h|top|left|right|bottom|z"
    r"|opacity|transition|duration|overflow|object|inset|col-span|cursor)-[\w./\[\]#%-]+)"
)


def _tailwind(source: CodeText) -> list[int]:
    """Lines whose class list has two or more utilities. Bootstrap has a few of the same
    names, so this is only read in a repo set up for Tailwind and not for Bootstrap."""
    lines = []
    for m in _CLASSES.finditer(source.code):
        classes = source.text[m.end() : m.end() + 600].split(m.group(1), 1)[0].split()
        if sum(bool(_UTILITY.fullmatch(name)) for name in classes) >= 2:
            lines.append(source.line_at(m.start()))
    return lines


def _bootstrap(source: CodeText) -> list[int]:
    lines = []
    for m in _CLASSES.finditer(source.code):  # so not in a comment
        if _BOOTSTRAP_CLASS.match(source.text, m.start()):
            lines.append(source.line_at(m.start()))
    return lines


def _pages(source: CodeText, repo: RepoFacts) -> list[Hit]:
    hits: list[Hit] = []
    if source.suffix in (".jsx", ".tsx") and repo.react:
        # The line of the tag, not of the space or line break before it.
        tags = [source.line_at(m.end() - 1) for m in _JSX.finditer(source.code)]
        hits += hits_of("react", tags)
    if source.suffix in (".js", ".html", ".htm", ".php") and not _OWN_DOLLAR.search(source.code):
        for hit in hits_of("jquery", matches(source, _JQUERY)):
            more = matches(source, _JQUERY_MORE)
            hits.append(Hit(hit.skill_id, hit.uses, hit.lines + more))
    if source.suffix in _MARKUP_FILES and repo.bootstrap:
        hits += hits_of("bootstrap", _bootstrap(source))
    if source.suffix in _MARKUP_FILES and repo.tailwind:
        hits += hits_of("tailwind-css", _tailwind(source))
    return hits
