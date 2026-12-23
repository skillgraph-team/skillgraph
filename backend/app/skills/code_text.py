"""Separates the code in a source file from its comments and strings (M18.3), so that a
name in a comment is never counted as a use.

`read_code(path, content, language)` gives a `CodeText`:
- `lines`: the file's lines, as they are;
- `code`: the same text, same length, with comments and the inside of strings replaced by
  spaces. The same position is therefore the same place in both. Code inside a string
  (`f"{np.mean(x)}"`, `${total}`) stays;
- `strings`: where each string starts and what it holds (SQL queries are in there).

A notebook (`.ipynb`) holds the code of its cells only (app/ingestion/notebooks.py): it is
read as a file of its `language`, and its line numbers aren't those of the file on GitHub.

It isn't a parser: it only knows how each language writes comments and strings
(`_SYNTAX`, by file extension). A one-line string never runs past the end of its line, so
a stray quote (an apostrophe in HTML, broken code) costs one line, not the whole file.
Every step moves forward in the text, so a hostile file can't make it slow.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import PurePosixPath

MAX_CHARS = 20_000
"""The import's own limit for a code file (M18.2); a longer text is cut here."""


@dataclass(frozen=True)
class _Syntax:
    comments: tuple[str, ...] = ()
    """Regular expressions that start a comment running to the end of the line."""
    blocks: tuple[tuple[str, str], ...] = ()
    quotes: tuple[str, ...] = ()
    long_quotes: tuple[str, ...] = ()
    """Quotes whose string may span several lines."""
    code_open: str = ""
    """What starts code inside a string: `{` or `${` or `#{`."""
    code_quotes: tuple[str, ...] = ()
    """The quotes whose strings can hold code."""
    heredoc: str = ""
    """A regular expression with the group `end`: the word that ends a string running over
    the next lines (PHP `<<<SQL`)."""
    code_prefix: str = ""
    """If set, only strings with one of these letters just before the quote hold code."""
    raw: str = ""
    """A regular expression that starts a string without escapes, with the group `tag`; what
    ends it is in `_raw_end` (C++ `R"(...)"`, Rust `r#"..."#`, Ruby `%w[...]`)."""
    nested: bool = False
    """A block comment may hold another one."""
    regexes: bool = False
    """`/.../` is a regular expression where a value can start; read as a string."""


_SLASHES = (r"//",)
_STARS = (("/*", "*/"),)
_HASH = (r"(?<!\S)#",)
_IF_0 = ("#if 0", "#endif")

_PYTHON = _Syntax(
    comments=("#",),
    quotes=('"', "'"),
    long_quotes=('"""', "'''"),
    code_open="{",
    code_quotes=('"', "'", '"""', "'''"),
    code_prefix="fF",
)
_JAVASCRIPT = _Syntax(_SLASHES, _STARS, ('"', "'"), ("`",), "${", ("`",), regexes=True)
_JAVA = _Syntax(_SLASHES, _STARS, ('"', "'"), ('"""',))
_SWIFT = _Syntax(_SLASHES, _STARS, ('"', "'"), ('"""',), nested=True, regexes=True)
_KOTLIN = _Syntax(_SLASHES, _STARS, ('"', "'"), ('"""',), "${", ('"', '"""'), nested=True)
_DART = _Syntax(_SLASHES, _STARS, ('"', "'"), ('"""', "'''"), "${", ('"', "'", '"""', "'''"))
_CSHARP = _Syntax(
    _SLASHES,
    (*_STARS, ("#if false", "#endif")),
    ('"', "'"),
    ('"""',),
    "{",
    ('"', '"""'),
    code_prefix="$",
)
_VERBATIM = '@"'
"""C#'s `@"..."`: several lines, `""` for a quote, and `\\` is an ordinary character."""
_GO = _Syntax(_SLASHES, _STARS, ('"', "'"), raw="(?P<tag>`)")
_PHP = _Syntax(
    (r"//", r"#(?!\[)"), _STARS, (), ('"', "'"), heredoc=r"<<<[ \t]*[\"']?(?P<end>[A-Za-z_]\w*)"
)
_RUBY = _Syntax(
    _HASH,
    (("\n=begin", "\n=end"),),
    ('"', "'"),
    (),
    "#{",
    ('"',),
    heredoc=r"<<[~-][\"']?(?P<end>[A-Z_]\w*)",
    raw=r"%[wWqQiIr]?(?P<tag>[\[({<]|(?<=[wWqQiIr])[|!/])",
    regexes=True,
)
_R = _Syntax(("#",), (), (), ('"', "'"))
_QUOTE_LETTER = ("'\"'", "")
"""The letter `'"'`, where `'` doesn't open a string: it doesn't open one either."""
_RUST = _Syntax(
    _SLASHES,
    (*_STARS, _QUOTE_LETTER),
    (),
    ('"',),
    raw=r"(?<!\w)b?r(?P<tag>#{0,9})\"",
    nested=True,
)
_SCALA = _Syntax(_SLASHES, (*_STARS, _QUOTE_LETTER), ('"',), ('"""',), nested=True)
_SHELL = _Syntax(_HASH)
_POWERSHELL = _Syntax(_HASH, (("<#", "#>"),))
_YAML = _Syntax(_HASH, (("{{/*", "*/"), ("{{- /*", "*/")))  # the blocks are Helm's
_JINJA = _Syntax(_HASH, (("{#", "#}"),))
_INI = _Syntax((*_HASH, r"(?<![^\n])[ \t]{0,50};"))
_XML = _Syntax((), (("<!--", "-->"),))
_SQL = _Syntax(
    # `#` is MySQL's, only at the start of a line; `{# #}` is dbt's.
    (r"--", r"(?<![^\n])[ \t]{0,50}#"),
    (*_STARS, ("{#", "#}")),
    ("'",),
)
_MARKUP = _Syntax((), (("<!--", "-->"), ("{{--", "--}}")))  # the second is Blade's
_C_LIKE = _Syntax(
    _SLASHES,
    (*_STARS, _IF_0),
    ('"', "'"),
    raw=r"(?<!\w)(?:u8|[uUL])?R\"(?P<tag>\w{0,16})\(",
)
_HCL = _Syntax(("#", "//"), _STARS, ('"',), (), "${", ('"',), heredoc=r"<<-?(?P<end>[A-Za-z_]\w*)")
_GROOVY = _Syntax(_SLASHES, _STARS, ('"', "'"), ('"""', "'''"), regexes=True)
_MATLAB = _Syntax(  # `.m` is Objective-C's too
    (r"%(?!\{[ \t]*\n)", r"//"), (*_STARS, ("%{", "%}")), ('"', "'")
)
_CSS = _Syntax((), _STARS)
_SCSS = _Syntax(_SLASHES, _STARS)
_PLAIN = _Syntax()

_SYNTAX: dict[str, _Syntax] = {
    **dict.fromkeys((".py", ".pyw"), _PYTHON),
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"), _JAVASCRIPT),
    ".java": _JAVA,
    ".swift": _SWIFT,
    **dict.fromkeys((".kt", ".kts"), _KOTLIN),
    ".dart": _DART,
    ".cs": _CSHARP,
    ".go": _GO,
    ".php": _PHP,
    ".rb": _RUBY,
    ".r": _R,
    ".rs": _RUST,
    ".scala": _SCALA,
    ".sql": _SQL,
    **dict.fromkeys((".sh", ".bash", ".conf", ".toml", ".htaccess"), _SHELL),
    ".ps1": _POWERSHELL,
    **dict.fromkeys((".yml", ".yaml"), _YAML),
    ".j2": _JINJA,
    **dict.fromkeys((".ini", ".cfg", ".properties"), _INI),
    ".xml": _XML,
    ".m": _MATLAB,
    ".groovy": _GROOVY,
    **dict.fromkeys((".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".ino"), _C_LIKE),
    ".tf": _HCL,
    ".prisma": _C_LIKE,
    ".scss": _SCSS,
    ".css": _CSS,
    **dict.fromkeys((".html", ".htm", ".vue", ".svelte"), _MARKUP),
}

_NOTEBOOK_AS = {
    **{"Python": ".py", "R": ".r", "Scala": ".scala", "C#": ".cs", "JavaScript": ".js"},
    **{"TypeScript": ".ts", "Java": ".java", "Kotlin": ".kt", "SQL": ".sql", "Go": ".go"},
    **{"C++": ".cpp", "Rust": ".rs", "Shell": ".sh", "PowerShell": ".ps1", "MATLAB": ".m"},
}
"""The file ending whose rules a notebook's code follows."""

_PREFIX = re.compile(r"[A-Za-z$@]*$")
_NOT_NEWLINE = re.compile(r"[^\n]")
_SCRIPT = re.compile(r"<script\b[^>\n]{0,200}>", re.IGNORECASE)
_SCRIPT_END = re.compile(r"</script", re.IGNORECASE)
_PHP_START = re.compile(r"<\?(?:php\b|=)", re.IGNORECASE)
_PHP_END = re.compile(r"\?>")


@dataclass(frozen=True)
class CodeText:
    path: str
    text: str
    code: str
    strings: list[tuple[int, str]] = field(default_factory=list)
    suffix: str = ""
    """The file ending, in lowercase; for a notebook, that of its language."""

    markup: list[tuple[int, int]] = field(default_factory=list)
    """Where a page (HTML, Vue, PHP) isn't code."""
    bare: bool = False
    """A kind of file whose strings aren't read apart: YAML, XML, shell..."""

    @property
    def is_notebook(self) -> bool:
        return self.path.lower().endswith(".ipynb")

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @cached_property
    def lines(self) -> list[str]:
        return self.text.split("\n")

    @cached_property
    def _starts(self) -> list[int]:
        starts = [0]
        for line in self.lines:
            starts.append(starts[-1] + len(line) + 1)
        return starts

    def line_at(self, position: int) -> int:
        """The line number (from 1) of a position in the text."""
        return bisect_right(self._starts, position, hi=len(self.lines))

    def start_of(self, line: int) -> int:
        """The position where a line (from 1) starts."""
        return self._starts[line - 1]

    def without(self, spans: list[tuple[int, int]]) -> str:
        """`code` with these parts (the imports) replaced by spaces too."""
        return _blank(self.code, spans)


def _suffix(path: str, language: str | None) -> str:
    name = PurePosixPath(path).name.lower()
    if name == ".htaccess":
        return name
    suffix = PurePosixPath(name).suffix
    return _NOTEBOOK_AS.get(language or "", suffix) if suffix == ".ipynb" else suffix


def read_code(path: str, content: str, language: str | None = None) -> CodeText:
    # Same length: the positions, and so the line numbers, don't move.
    text = content[:MAX_CHARS].replace("\r", " ").replace("\ufeff", " ")
    suffix = _suffix(path, language)
    syntax = _SYNTAX.get(suffix, _PLAIN)
    name = PurePosixPath(path).name.lower()
    if name.startswith("dockerfile") or suffix == ".dockerfile":
        syntax = _SHELL
    elif name == "jenkinsfile":
        syntax = _GROOVY
    starts_as_page = path.lower().endswith(".blade.php") or text.lstrip().startswith("<")
    if syntax is _PHP and not _PHP_START.search(text) and not starts_as_page:
        syntax, page = _PHP, False  # a piece of PHP without its opening tag
    else:
        page = syntax in (_PHP, _MARKUP)
    if not page:
        code, strings = _scan(text, syntax, 0, len(text))
        bare = not (syntax.quotes or syntax.long_quotes)
        return CodeText(path, text, code, strings, suffix, bare=bare)

    # A page: markup, with PHP or JavaScript between tags. Read apart, so that an
    # apostrophe in the page's text doesn't open a string in the code.
    first = _SCRIPT if syntax is _MARKUP else _PHP_START
    last = _SCRIPT_END if syntax is _MARKUP else _PHP_END
    inside = _JAVASCRIPT if syntax is _MARKUP else _PHP
    parts: list[str] = []
    markup = []
    strings = []
    position = 0
    while position < len(text):
        tag = first.search(text, position)
        code_start = tag.end() if tag else len(text)
        parts.append(_scan(text, _MARKUP, position, code_start)[0])
        markup.append((position, code_start))
        end = last.search(text, code_start)
        code_end = end.start() if end else len(text)
        code, found = _scan(text, inside, code_start, code_end)
        parts.append(code)
        strings.extend(found)
        position = code_end
    return CodeText(path, text, "".join(parts), strings, suffix, markup)


def _blank(text: str, spans: list[tuple[int, int]]) -> str:
    parts: list[str] = []
    done = 0
    for start, end in sorted(spans):
        start = max(start, done)
        if end <= start:
            continue
        parts += [text[done:start], _NOT_NEWLINE.sub(" ", text[start:end])]
        done = end
    return "".join([*parts, text[done:]])


@dataclass
class _String:
    """A string being read, and the brackets open in the code inside it."""

    quote: str
    start: int
    holds_code: bool
    brackets: int = 0


_BRACKETS = {"(": ")", "[": "]", "{": "}", "<": ">"}
_REGEX = re.compile(r"(?:\\.|\[(?:\\.|[^\]\\\n]){0,300}\]|[^/\\\[\n]){1,500}/")
_REGEX_USED = re.compile(r"[a-z]{0,8}\s{0,9}\.\s{0,9}(?:test|exec|match|source|replace)\b")
_TAKES_VALUE = re.compile(r"\b(?:return|typeof|case|in|of|if|elsif|unless|when|and|or|not|while)$")


def _raw_end(tag: str, opening: str) -> str:
    if 'R"' in opening:
        return f'){tag}"'
    return _BRACKETS.get(tag) or (tag if tag in ("`", "|", "!", "/") else f'"{tag}')


def _regex_end(text: str, start: int, end: int) -> int | None:
    """Where the regular expression that starts at this `/` ends (its last `/`), or the end of
    the line; None for a division or a tag."""
    line_start = text.rfind("\n", max(0, start - 200), start) + 1
    before = text[max(line_start, start - 200) : start]
    said = before.rstrip()
    closed = _REGEX.match(text, start + 1, end)
    if text[start + 1 : start + 2] in ("", ">", "\n") or said.endswith("<"):
        return None
    stop = text.find("\n", start, end)
    cut_off = closed is None and stop < 0  # the file's last line: hide too much, not too little
    if said and not said.endswith("*/") and said[-1] not in "(,=:[!&|?{};+-*%~^>":
        called = closed is not None and _REGEX_USED.match(text, closed.end())
        # Ruby: `split /,/`; a division has a space on both sides, or on none.
        argument = before != said and not text[start + 1].isspace() and said[-1].isalnum()
        if not (
            (said[-1] == ")" and (called or cut_off))
            or (argument and (closed or cut_off))
            or _TAKES_VALUE.search(said)
        ):
            return None
    if closed:
        return closed.end() - 1
    if not said and text[start + 1].isspace():  # a division over two lines
        return None
    return end if stop < 0 else stop


def _nested_end(text: str, opening: str, closing: str, start: int, end: int) -> int:
    depth = 1
    for m in re.compile(f"{re.escape(opening)}|{re.escape(closing)}").finditer(text, start, end):
        depth += 1 if m.group() == opening else -1
        if depth == 0:
            return m.end()
    return end


def _scan(text: str, syntax: _Syntax, start: int, end: int) -> tuple[str, list[tuple[int, str]]]:
    """text[start:end] with comments and strings blanked, and the strings."""
    quotes = (*syntax.long_quotes, *syntax.quotes)
    openers = [
        *(f"(?P<c{i}>{c})" for i, c in enumerate(syntax.comments)),
        *(f"(?P<b{i}>{re.escape(b)})" for i, (b, _) in enumerate(syntax.blocks)),
        *([f"(?P<heredoc>{syntax.heredoc})"] if syntax.heredoc else []),
        *([f"(?P<raw>{syntax.raw})"] if syntax.raw else []),
        *(["/"] if syntax.regexes else []),
        *(re.escape(q) for q in quotes),
    ]
    if not openers:
        return text[start:end], []
    several_lines = (*syntax.long_quotes, _VERBATIM)
    in_code = re.compile("|".join(openers))
    in_nested = re.compile("|".join([*openers, r"[{}\n]"]))
    in_string = {
        q: re.compile(
            "|".join(
                [r"\\.", re.escape(q)]
                + ([] if q in syntax.long_quotes else [r"\n"])
                + ([r"\{\{"] if syntax.code_open == "{" else [])
                + ([re.escape(syntax.code_open)] if syntax.code_open else [])
            ),
            re.DOTALL,
        )
        for q in quotes
    }
    if syntax is _CSHARP:
        in_string[_VERBATIM] = re.compile(r'""|"|\{\{|\{')

    blanks: list[tuple[int, int]] = []
    strings: list[tuple[int, str]] = []
    open_strings: list[_String] = []  # innermost last
    reading_code = True
    position = start
    while position < end:
        if reading_code:
            m = (in_nested if open_strings else in_code).search(text, position, end)
            if m is None:
                break
            token, position = m.group(), m.end()
            kind = m.lastgroup or ""
            if m.groupdict().get("heredoc"):
                body = text.find("\n", m.end(), end)
                word = re.compile(rf"\n[ \t]*{m.group('end')}\b")
                stop_at = word.search(text, body, end) if body >= 0 else None
                body = end if body < 0 else body + 1
                position = stop_at.start() if stop_at else end
                position = max(position, body)
                blanks.append((body, position))
                strings.append((body, text[body:position]))
            elif m.groupdict().get("raw"):
                closing = _raw_end(m["tag"], m["raw"])
                if m["tag"] in _BRACKETS and 'R"' not in m["raw"]:  # %r{a{2}}
                    stop = _nested_end(text, m["tag"], closing, m.end(), end) - 1
                    position = stop if text[stop] == closing else end
                else:
                    stop = text.find(closing, m.end(), end)
                    position = end if stop < 0 else stop
                blanks.append((m.end(), position))
                strings.append((m.end(), text[m.end() : position]))
                position = min(position + 1, end)
            elif kind.startswith("c"):
                stop = text.find("\n", m.start(), end)
                position = end if stop < 0 else stop
                blanks.append((m.start(), position))
            elif kind.startswith("b"):
                opening, closing = syntax.blocks[int(kind[1:])]
                if syntax.nested:
                    position = _nested_end(text, opening, closing, m.end(), end)
                else:
                    stop = text.find(closing, m.end(), end)
                    position = end if stop < 0 else stop + len(closing)
                blanks.append((m.start(), position))
            elif token == "/":
                regex_end = _regex_end(text, m.start(), end)
                if regex_end is not None:
                    blanks.append((m.end(), regex_end))
                    strings.append((m.end(), text[m.end() : regex_end]))
                    position = min(regex_end + (text[regex_end : regex_end + 1] == "/"), end)
            elif token == "{":
                open_strings[-1].brackets += 1
            elif token == "}":
                if open_strings[-1].brackets:
                    open_strings[-1].brackets -= 1
                else:  # back in the string around this code
                    reading_code = False
            elif token == "\n":  # a one-line string never goes past its line
                while open_strings and open_strings[-1].quote not in several_lines:
                    open_strings.pop()
            else:
                prefix = _PREFIX.findall(text[max(start, m.start() - 2) : m.start()])[0]
                holds_code = token in syntax.code_quotes and (
                    not syntax.code_prefix or any(c in syntax.code_prefix for c in prefix)
                )
                verbatim = syntax is _CSHARP and token == '"' and "@" in prefix
                quote = _VERBATIM if verbatim else token
                open_strings.append(_String(quote, m.end(), holds_code))
                reading_code = False
            continue

        string = open_strings[-1]
        found = in_string[string.quote].search(text, position, end)
        if found is None:
            blanks.append((position, end))
            strings.append((string.start, text[string.start : end]))
            break
        token = found.group()
        if token == string.quote or token == "\n" or (token == '"' and string.quote == _VERBATIM):
            blanks.append((position, found.start()))
            strings.append((string.start, text[string.start : found.start()]))
            open_strings.pop()
            reading_code = True
        elif token == syntax.code_open and string.holds_code:
            blanks.append((position, found.end()))
            reading_code = True
        else:
            blanks.append((position, found.end()))
        position = found.end()

    return _blank(text[start:end], [(a - start, b - start) for a, b in blanks]), strings
