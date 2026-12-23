"""What of a source file may be shown (M18.3): `shown_lines(source)` gives its lines for quotes
and excerpts. Student repos often hold passwords, and no rule recognizes them all, so it works
the other way round: **a value is replaced by "…" unless it is of a kind known to be harmless.**

- Code keeps its names, calls and structure. A string is shown only if `_harmless` says so (a
  route, a file name, a word of data/shown_words.txt), if it is what an import names, or if it is
  SQL, without the values inside. Long numbers, and the text between JSX tags, are hidden.
- Files without strings of their own (YAML, XML, shell, Dockerfile, HTML...) keep the names of
  settings, tags and variables; each other word must be harmless.
- Comments are left out: they never count, and can hold orders to the AI. A line with nothing
  else is empty here.

A name is shown even if someone used their password as a name, a file name or a route.
"""

import re
from functools import cache

from app.skills.code_imports import imports_of
from app.skills.code_sql import is_sql
from app.skills.code_text import MAX_CHARS, CodeText
from app.skills.taxonomy import DATA_DIR

HIDDEN = "…"

_FILE = (
    r"[\w*./-]+\.(?:csv|tsv|txt|json|ya?ml|toml|ini|cfg|conf|env|xml|html?|css|scss|md|rst|lock|log|db"
    r"|sqlite3?|xlsx?|parquet|pkl|png|jpe?g|svg|gif|pdf|py|ipynb|jsx?|tsx?|mjs|cjs|vue|svelte|java"
    r"|kts?|gradle|jar|war|php|cs|csproj|sln|dart|go|mod|sum|rb|rs|swift|scala|sql|sh|ps1|c|h|cpp"
    r"|hpp|ino|tf|service)"
)
_HARMLESS = re.compile(
    rf"/|{_FILE}"
    r"|/[\w\-./{}<>:*\[\]]*"  # a route or an absolute path
    r"|[\w/-]*<\w+:\w+>[\w/<>:-]*"  # Django's: orders/<int:id>/
    r"|\.{1,2}(?:/[\w.-]+)*/?"
    r"|v?\d{1,4}(?:\.\d{1,4}){0,3}"
    r"|-[A-Za-z]|--[a-z][a-z-]*"  # a flag, never with its value
    r"|\*:\d{1,5}"  # any address, this port
    r"|\$\w+|\$\{\w+\}"
    r"|[\w-]+/[\w-]+@v\d[\d.]*"  # an action of GitHub
    r"|(?:[a-z0-9-]+\.)*[a-z0-9-]*/?v\d(?:(?:alpha|beta)\d)?"  # apiVersion: apps/v1
    r"|(?:aws|google|azurerm|kubernetes|docker|snowflake|helm|mongodbatlas)_[a-z0-9_]+"
)
_IMAGE = re.compile(r"([a-z0-9-]+):([\w.-]+)")
_ADDRESS = re.compile(
    r"(?:jdbc:)?([a-z0-9]+)(?:\+([a-z0-9]+))?:(?://|(?:host|dbname|server)=)?", re.IGNORECASE
)
_ADDRESS_START = re.compile(r"(?:jdbc:)?([a-z0-9]+)(?:\+[a-z0-9]+)?:(?://|\w+=)?$")
_STYLE = re.compile(
    r"(?:[a-z-]+:)*-?(?:flex|grid|hidden|(?:flex|grid|items|justify|gap|space|text|bg|border|rounded"
    r"|shadow|font|leading|max-w|min-h|[pm][xytrbl]?|w|h|btn|navbar|nav|card|form|input|col|row"
    r"|badge|alert|table|modal|container)(?:-[a-z0-9]{1,9}){0,3}|btn|row|col|container)"
)
MIN_FRAGMENT = 12
_NAME_OR_CALL = re.compile(r"[A-Za-z_]\w{2,}\W*$")
"""Ends with a name, or a call or index of one: not `x = $(` or `a =`."""
_SPECIFIER = re.compile(r"[\w@./:~$-]+")


@cache
def _words() -> frozenset[str]:
    text = (DATA_DIR / "shown_words.txt").read_text(encoding="utf-8")
    lines = text[text.index("===") :].split("\n")
    return frozenset(w for line in lines if not line.startswith("===") for w in line.split())


def _harmless(value: str) -> bool:
    if len(value) <= 1 or value in _words() or _HARMLESS.fullmatch(value):
        return True
    image = _IMAGE.fullmatch(value)  # python:3.12-slim
    return image is not None and all(
        part in _words() or re.fullmatch(r"[\d.]{1,9}", part)
        for part in (image.group(1), *image.group(2).split("-"))
    )


def _hidden(value: str) -> str:
    """As many lines as before, so that the numbers of the lines after it stay right."""
    return HIDDEN + "\n" * value.count("\n")


def _value(value: str) -> str:
    """A string's content: all of it, the start of an address (`mysql:`), or nothing."""
    if not value.strip() or all(_harmless(word) for word in value.split()):
        return value
    address = _ADDRESS.match(value)
    if address and all(p.lower() in _words() for p in address.groups() if p):
        return address.group() + _hidden(value)
    return _hidden(value)


# --- code ------------------------------------------------------------------------------------

_LONG_NUMBER = re.compile(r"(?<![\w.])(?:0x)?\d[\da-fA-F_]{4,}\w*")
_IN_SQL = re.compile(
    r"'[^'\\]*\\'.*?(?:;|$)"  # \' ends the text or not: it depends on the database
    r"|'(?:[^']|'')*(?:'|$)|\"[^\"]*(?:\"|$)|\$\$.*?(?:\$\$|$)"
    r"|(?P<comment>--[^\n]*|/\*.*?(?:\*/|$)|(?<![^\n])[ \t]*#[^\n]*|\{#.*?(?:#\}|$))"
    r"|(?<![\w.])\d{5,}|(?<=identified by )[^\s']\S*",
    re.DOTALL | re.IGNORECASE,
)
_PATTERN_CALL = re.compile(r"\bpreg_\w+\(\s*[\"']$")
"""PHP writes its regular expressions as strings: '/x/' looks like a route."""
_CLASS_LIST = re.compile(r"class(?:Name)?=\{?[\"'`]$")
_TAG_END = re.compile(
    # `<p a="…"`, `</p`; not `useState<string`, `Map<Key`
    r"(?:</[A-Za-z][\w.]*|(?:(?<![\w$])<|<(?=[a-z])(?!string|number|boolean|any|unknown|void|never"
    r"|object|null))(?:[A-Za-z][\w.]*(?:\s[^<>]*)?)?)/?$"
)
_TAG_TEXT = re.compile(r"([>}])([^<>{}]*)(?=(</?|\{|$))")
_KEYWORD = re.compile(
    r"\s*(?:else|return|export|import|const|let|var|function|async|class|interface|type|enum|case"
    r"|default|catch|finally|while|if|for|do|try|from|as|extends|declare|abstract|public|private)\b"
)


def _sql(text: str) -> str:
    def shown(m: re.Match[str]) -> str:
        return "\n" * m.group().count("\n") if m["comment"] else _hidden(m.group())

    return _IN_SQL.sub(shown, text)


def _code(source: CodeText, start: int, end: int, imported: list[tuple[int, int]]) -> str:
    text, parts, done = source.text, [], start
    first_line = source.line_at(start)
    broken: set[int] = set()
    """Lines (from 0, in this part) with a string that nothing closes: a missing quote turns
    what is code and what is a string around."""
    for at, value in source.strings:
        if at < done or at >= end:
            continue  # inside the last string, or in another part
        before = source.code[done:at]
        stop = at + len(value)
        parts.append(before)
        quote = text[at - 1] if at else ""
        if quote in "\"'`" and quote and (stop == end or text[stop] == "\n"):
            broken.add(source.line_at(at + len(value)) - first_line)
            if stop == end and len(text) < MAX_CHARS:
                broken.add(-1)  # open to the end: the missing quote can be any one before
        if any(s <= at <= e for s, e in imported) and _SPECIFIER.fullmatch(value):
            parts.append(value)
        elif is_sql(value):
            parts.append(_sql(value))
        elif _PATTERN_CALL.search(before[-40:]):
            parts.append(_hidden(value))
        elif _CLASS_LIST.search(source.code[max(0, at - 14) : at]):
            parts.append(_styles(value))
        else:
            parts.append(_value(value))
        done = max(stop, done)
    parts.append(source.code[done:end])
    shown = _LONG_NUMBER.sub(HIDDEN, "".join(parts))
    if source.suffix in (".jsx", ".tsx", ".js"):
        shown = _without_tag_text(shown)
    lines = shown.split("\n")
    first = next((n for n, line in enumerate(lines) if re.search("[\"'`]", line)), 0)
    for n in range(first, len(lines)) if -1 in broken else broken:
        lines[n] = re.split("[\"'`]", lines[n], maxsplit=1)[0] + HIDDEN
    return "\n".join(lines)


def _styles(value: str) -> str:
    return re.sub(r"\S+", lambda m: m.group() if _STYLE.fullmatch(m.group()) else HIDDEN, value)


def _without_tag_text(code: str) -> str:
    """`<p>Hello</p>`: what stands between two tags."""

    def shown(m: re.Match[str]) -> str:
        opening, said, after = m.groups()
        if not re.search(r"\w", said):
            return m.group()
        in_tag = opening == ">" and _TAG_END.search(code[max(0, m.start() - 300) : m.start()])
        if not in_tag and after != "</":
            arrow = code[max(0, m.start() - 1) : m.start()] == "="
            if arrow or _KEYWORD.match(said):
                return m.group()
            if re.search(r"[;=()\[\]]", said):  # code, unless words follow `{name}` directly
                line, newline, rest = said.partition("\n")
                text = opening == "}" and re.match(r"\s*\w", line) and ";" not in line
                return opening + HIDDEN + newline + rest if text else m.group()
        return opening + _hidden(said)

    return _TAG_TEXT.sub(shown, code)


# --- settings, commands and pages ------------------------------------------------------------

_KEY = re.compile(
    r"\s*(?:-\s+)*(?:[\"']?[A-Za-z_][\w.$/-]*[\"']?\s*(?::(?=\s|$|[\"'\[{])|=(?!=)(?=\s*\S))"
    r"|\[[\w. -]+\]\s*$|\w+\(\)\s*\{)?"
)
"""`- name:`, `"scripts":`, `url = `, `[section]`, `backup() {`."""
_PART = re.compile(
    r"\$?\{\{(?P<expression>[^{}\n]{0,300})\}\}"
    r"|(?P<name></?[A-Za-z][\w:.-]*|[\w:.@-]+=(?=[^\s=]))"  # <tag, name=
    r"|(?P<quote>[\"'`])(?P<value>(?:\\.|(?!(?P=quote)).)*)(?P=quote)"
    r"|(?P<open>[\"'`].*)"
    r"|(?P<word>[^\s\"'`,;()\[\]{}<>|&=]+)"
)
_NAMES = {  # words that are names there
    **dict.fromkeys((".css", ".scss"), re.compile(r"[.&@$][\w-]+")),
    ".ps1": re.compile(
        r"-[A-Z][a-z]+|(?:Get|New|Set|Add|Remove|Enable|Disable|Import|Install|Start|Stop|Write"
        r"|Invoke)-[A-Z][A-Za-z]+"
    ),
}


def _setting(line: str, *, page: bool, names: re.Pattern[str] | None) -> str:
    key = "" if page else _KEY.match(line).group()  # type: ignore[union-attr]  # it can be empty
    in_class = False

    def shown(m: re.Match[str]) -> str:
        nonlocal in_class
        was_class, in_class = in_class, m["name"] in ("class=", "className=")
        if m["expression"] is not None:
            return re.sub(r"([\"'`]).*", rf"\1{HIDDEN}", m.group())
        if m["name"]:
            return m.group()
        if m["quote"]:
            value = _styles(m["value"]) if was_class else _value(m["value"])
            return m["quote"] + value + m["quote"]
        word = m["word"]
        if word and (_harmless(word) or names and names.fullmatch(word)):
            return m.group()
        return _value(word) if word else HIDDEN

    rest = _PART.sub(shown, line[len(key) :])
    return key + re.sub(rf"{HIDDEN}(?:\s*{HIDDEN})+", HIDDEN, rest)


def _settings(source: CodeText, start: int, end: int, *, page: bool) -> str:
    names = _NAMES.get(source.suffix)
    lines = source.code[start:end].split("\n")
    return "\n".join(_setting(line, page=page, names=names) for line in lines)


def shown_lines(source: CodeText) -> list[str]:
    """One for each line of the file; empty when only a comment was there."""
    if source.suffix == ".sql":
        text = _sql(source.text)
    elif source.bare:
        text = _settings(source, 0, len(source.text), page=False)
    else:
        imported = [(i.start, i.end) for i in imports_of(source)]
        parts, done = [], 0
        for start, end in [*source.markup, (len(source.text), len(source.text))]:
            parts.append(_code(source, done, start, imported))
            parts.append(_settings(source, start, end, page=True))
            done = end
        text = "".join(parts)
    return [line.rstrip() for line in text.split("\n")]


def quotable(line: str, original: str) -> str | None:
    """What of a shown line is exactly in the file: the line, without a comment at its end."""
    text = line.strip()
    return text if text and HIDDEN not in text and text in original else None


def fragment(line: str, original: str) -> str | None:
    """The start of a line, before the first thing hidden: `con = psycopg.connect(`. Text that
    is shown inside the last bracket stays (`db.execute("SELECT id FROM`). None when it is too
    short to say something."""
    text = line.split(HIDDEN, 1)[0].strip()
    if _ADDRESS_START.search(text) and len(text) >= MIN_FRAGMENT:
        return text if text in original else None
    opened = [i for i, c in enumerate(text) if c in "([{" and _stays_open(text, i)]
    if opened and not re.match(r"[fr]?[\"'`].{12}", text[opened[-1] + 1 :]):
        text = text[: opened[-1] + 1]
    else:
        text = _without_last_quote(text)
    if "<" in text:
        text = re.sub(r"\s+[\w:@-]+=$", "", text)  # an attribute without its value
    good = len(text) >= MIN_FRAGMENT and _NAME_OR_CALL.search(text) and text in original
    return text if good else None


def _stays_open(text: str, position: int) -> bool:
    closing = {"(": ")", "[": "]", "{": "}"}[text[position]]
    after = text[position + 1 :]
    return after.count(closing) <= after.count(text[position])


def _without_last_quote(text: str) -> str:
    if text and text[-1] in "\"'`" and text.count(text[-1]) % 2:
        return text[:-1].rstrip()
    return text


def any_part(line: str, original: str) -> str | None:
    """The last choice for a quote: a database's address (`jdbc:oracle:`), else the first part
    with two letters."""
    pieces = [piece.strip() for piece in line.split(HIDDEN)]
    good = [p for p in pieces if len(re.findall(r"[^\W\d_]", p)) >= 2 and p in original]
    for piece in good:
        address = _ADDRESS_START.search(piece)
        if address and address[1] in _words():
            return address.group()
    return _without_last_quote(good[0]) or None if good else None
