"""Reads what a source file imports (M18.3): the package and the names it brings in.

    imports_of(read_code("app.py", "import pandas as pd"))
    # [Import(family="python", package="pandas", names=("pd",), start=0, end=19)]

One small reader per import style (`_READERS`, by file extension). `names` is empty when
the import doesn't say what it brings in (`import java.util.*`, C#, Dart). Imports are
looked for in the code only, never in comments or strings, and an unusual import is
simply not found.
"""

import re
from collections.abc import Iterator
from typing import NamedTuple

from app.skills.code_text import CodeText


class Import(NamedTuple):
    family: str
    package: str
    names: tuple[str, ...]
    start: int
    end: int
    """Where the import is in the text: names there aren't uses."""


_NAME = re.compile(r"[A-Za-z_$][\w$]*")


def _local_name(part: str) -> str | None:
    """`a as b` and `a: b` bring in b, `a` brings in a."""
    words = _NAME.findall(part)
    return words[-1] if words else None


def _names(parts: str) -> tuple[str, ...]:
    return tuple(n for n in map(_local_name, parts.split(",")) if n)


# --- Python ------------------------------------------------------------------------------

_PYTHON = re.compile(
    r"^[ \t]*(?:from[ \t]+(?P<module>[\w.]+)[ \t]+import\b|import[ \t]+)", re.MULTILINE
)


def _python(source: CodeText) -> Iterator[Import]:
    code = source.code
    end = 0
    for m in _PYTHON.finditer(code):
        if m.start() < end:  # inside the last import's brackets
            continue
        end = _python_end(code, m.end())
        listed = code[m.end() : end].replace("(", " ").replace("\\", " ")
        module = m.group("module")
        for part in listed.split(","):
            words = part.split()
            if not words:
                continue
            name = words[2] if len(words) >= 3 and words[1] == "as" else words[0]
            if module is None:
                yield Import("python", words[0], (name.split(".")[0],), m.start(), end)
            elif words[0] == "*":
                yield Import("python", module, (), m.start(), end)
            else:
                yield Import("python", f"{module}.{words[0]}", (name,), m.start(), end)


def _python_end(code: str, start: int) -> int:
    line_end = code.find("\n", start)
    line_end = len(code) if line_end < 0 else line_end
    if "(" in code[start:line_end]:
        closing = code.find(")", start)
        return len(code) if closing < 0 else closing
    while code[start:line_end].rstrip().endswith("\\") and line_end < len(code):
        start = line_end + 1
        line_end = code.find("\n", start)
        line_end = len(code) if line_end < 0 else line_end
    return line_end


# --- JavaScript and TypeScript ----------------------------------------------------------------

_JS_FROM = re.compile(r"""\bfrom[ \t]{0,20}(["'])""")
_JS_BARE = re.compile(r"""^[ \t]*import[ \t]{0,20}(["'])""", re.MULTILINE)
_JS_REQUIRE = re.compile(r"""\brequire[ \t]{0,20}\([ \t]{0,20}(["'])""")
_JS_BINDING = re.compile(r"\b(?:const|let|var)\s{1,20}(\{[^{}]*\}|[\w$]+)\s{0,20}=[^=;]{0,60}$")
_JS_TYPE = re.compile(r"\btype\b")


def _javascript(source: CodeText) -> Iterator[Import]:
    code, text = source.code, source.text
    previous = 0
    for m in _JS_FROM.finditer(code):
        start = code.rfind("import", previous, m.start())
        clause = code[start + len("import") : m.start()]
        package, end = _js_specifier(text, m)
        previous = end
        if start < 0 or ";" in clause or "'" in clause or '"' in clause:
            continue
        names = _names(_JS_TYPE.sub(" ", clause).replace("{", ",").replace("}", ","))
        yield Import("javascript", package, names, start, end)
    for m in _JS_BARE.finditer(code):
        package, end = _js_specifier(text, m)
        yield Import("javascript", package, (), m.start(), end)
    for m in _JS_REQUIRE.finditer(code):
        package, end = _js_specifier(text, m)
        before = max(0, m.start() - 600)
        declared = max(code.rfind(word, before, m.start()) for word in ("const", "let ", "var "))
        binding = _JS_BINDING.match(code[declared : m.start()]) if declared >= 0 else None
        if binding is None:
            yield Import("javascript", package, (), m.start(), end)
        else:
            names = _names(binding.group(1).strip("{}"))
            yield Import("javascript", package, names, declared, end)


def _js_specifier(text: str, m: re.Match[str]) -> tuple[str, int]:
    """The string after `from`: read in the original text, the code has it blanked."""
    line_end = text.find("\n", m.end())
    line = text[m.end() : line_end if line_end >= 0 else len(text)]
    package = line.split(m.group(1), 1)[0]
    return package, m.end() + len(package)


# --- one import per line ------------------------------------------------------------------------

_JAVA = re.compile(
    r"^[ \t]*import[ \t]+(?:static[ \t]+)?([\w.]+?)(\.\*)?(?:[ \t]+as[ \t]+(\w+))?[ \t]*(?:;|$)",
    re.MULTILINE,
)
_SCALA = re.compile(r"^[ \t]*import[ \t]+([\w.]+)(?:\{([^{}\n]*)\})?", re.MULTILINE)
_CSHARP = re.compile(
    r"^[ \t]*(?:global[ \t]+)?using[ \t]+(?:static[ \t]+)?([\w.]+)[ \t]*;", re.MULTILINE
)
_PHP = re.compile(r"^[ \t]*use[ \t]+(?:function[ \t]+|const[ \t]+)?\\?([\w\\]+)([^;\n]*)",
                  re.MULTILINE)  # fmt: skip
_SWIFT = re.compile(r"^[ \t]*import[ \t]+(\w+)[ \t]*$", re.MULTILINE)
_DART = re.compile(r"^[ \t]*import[ \t]+[\"']", re.MULTILINE)
_RUBY = re.compile(r"^[ \t]*require[ \t]+[\"']", re.MULTILINE)


def _java(source: CodeText) -> Iterator[Import]:
    for m in _JAVA.finditer(source.code):
        package, star, alias = m.groups()
        names = () if star else (alias or package.rsplit(".", 1)[-1],)
        yield Import("java", package, names, m.start(), m.end())


def _scala(source: CodeText) -> Iterator[Import]:
    for m in _SCALA.finditer(source.code):
        package, listed = m.group(1).rstrip("."), m.group(2)
        names = _names(listed.replace("=>", " as ")) if listed else (package.rsplit(".", 1)[-1],)
        everything = listed is None and names[0] == "_"
        yield Import("java", package.removesuffix("._"), () if everything else names,
                     m.start(), m.end())  # fmt: skip


def _csharp(source: CodeText) -> Iterator[Import]:
    for m in _CSHARP.finditer(source.code):
        yield Import("csharp", m.group(1), (), m.start(), m.end())


def _php(source: CodeText) -> Iterator[Import]:
    for m in _PHP.finditer(source.code):
        package, rest = m.group(1).rstrip("\\"), m.group(2)
        if "{" in rest:  # use Illuminate\Http\{Request, Response};
            names = _names(rest.replace("{", ",").replace("}", ","))
        else:
            alias = _local_name(rest)
            names = (package.rsplit("\\", 1)[-1] if alias in (None, "as") else str(alias),)
        yield Import("php", package, names, m.start(), m.end())


def _swift(source: CodeText) -> Iterator[Import]:
    for m in _SWIFT.finditer(source.code):
        yield Import("swift", m.group(1), (), m.start(), m.end())


def _dart(source: CodeText) -> Iterator[Import]:
    for m in _DART.finditer(source.code):
        rest = source.text[m.end() : m.end() + 200].split("\n", 1)[0]
        if rest.startswith("package:"):
            package = re.split(r"[\"']", rest.removeprefix("package:"), maxsplit=1)[0]
            yield Import("dart", package, (), m.start(), m.end())


def _ruby(source: CodeText) -> Iterator[Import]:
    for m in _RUBY.finditer(source.code):
        rest = source.text[m.end() : m.end() + 200].split("\n", 1)[0]
        yield Import("ruby", re.split(r"[\"']", rest, maxsplit=1)[0], (), m.start(), m.end())


# --- Go -----------------------------------------------------------------------------------------

_GO = re.compile(r"^import[ \t]*(\(?)", re.MULTILINE)
_GO_LINE = re.compile(r'^[ \t]*(?:([\w.]+)[ \t]+)?"([^"\n]+)"')
_GO_VERSION = re.compile(r"/v\d+$")
_GO_AFFIX = re.compile(r"^go-|-go$|\.go$|\.v\d+$")
"""`github.com/redis/go-redis` is used as `redis`, `segmentio/kafka-go` as `kafka`."""


def _go(source: CodeText) -> Iterator[Import]:
    end = 0
    for m in _GO.finditer(source.code):
        if m.start() < end:  # inside the last import's brackets
            continue
        closing = source.code.find(")" if m.group(1) else "\n", m.end())
        end = len(source.code) if closing < 0 else closing
        position = m.end()
        for line in source.text[m.end() : end].split("\n"):
            found = _GO_LINE.match(line)
            if found:
                alias, package = found.groups()
                name = alias or _GO_AFFIX.sub("", _GO_VERSION.sub("", package).rsplit("/", 1)[-1])
                names = () if name in ("_", ".") else (name,)
                yield Import("go", package, names, position, position + len(line))
            position += len(line) + 1


_READERS = {
    **dict.fromkeys((".py", ".pyw"), _python),
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"), _javascript),
    **dict.fromkeys((".vue", ".svelte", ".html", ".htm"), _javascript),
    **dict.fromkeys((".java", ".kt", ".kts"), _java),
    ".scala": _scala,
    ".cs": _csharp,
    ".php": _php,
    ".dart": _dart,
    ".go": _go,
    ".swift": _swift,
    ".rb": _ruby,
}


def imports_of(source: CodeText) -> list[Import]:
    reader = _READERS.get(source.suffix)
    return list(reader(source)) if reader else []
