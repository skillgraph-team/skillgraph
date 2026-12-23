"""Finds the skills a repo's code uses (M18.3, D-048; fixed rules, no AI): `repo_code`
evidence, with the lines that show each one.

`find_in_code(repo, index, owned=..., weight=...)` reads `RepoInfo.code_files`:

1. **Imports** (app/skills/code_imports.py, data/imports.csv): the package is a skill, and
   its uses are the places where an imported name appears in the code outside imports,
   comments and strings. What is made from it in one step counts too
   (`router = APIRouter()`, then `@router.get`). An import that is never used is kept
   with `uses: 0`: the rules judge it weak. The repo's own modules are left out, even with
   a known package's name.
2. **Other signs**: configuration files, SQL, tests, components... (code_signals.py), REST
   routes (code_routes.py), databases and cloud services named in a call (code_services.py).
3. **The file's language**, when it has at least `MIN_LANGUAGE_LINES` lines of code. This is
   how a team repo can show a language (evidence model §9.9).

One finding per skill and file, and the best `FILES_PER_SKILL` files per skill: files the
person wrote in first, then the most uses. `limit_code_findings` then limits the pieces
per skill over all the repos.

The quote is one line, the clearest use; the location's `excerpt` is the code around it,
for the Evidence Agent. Values that could be a password are "…" there, and comments are left
out (app/skills/code_shown.py). A quote is exact, so it never holds anything hidden: another
use is quoted, else the start of the line, else the import the use needs.
`code_lines` counts the file's lines of code without its imports, so that the rules can see
an almost empty file. Configuration files have `config_lines` instead: a few lines are normal
there, so a short one is only doubtful (app/skills/who_decides.py).
`own_lines` is there for a project tool's starter files (app/skills/code_templates.py): the
lines the tool didn't write, `0` for a file nobody changed.
A notebook's location has no `lines`, and its link goes to the file: only its code cells are
read, so the line numbers aren't those on GitHub.
"""

import re
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote as url_quote

from app.db.models.sources import QUOTE_MAX_CHARS
from app.ingestion.github_repos import CodeFile, RepoInfo
from app.skills.code_hits import Hit, RepoFacts, merged
from app.skills.code_imports import Import, imports_of
from app.skills.code_routes import routes_in
from app.skills.code_services import services_in
from app.skills.code_shown import HIDDEN, any_part, fragment, quotable, shown_lines
from app.skills.code_signals import signals_in
from app.skills.code_templates import own_lines
from app.skills.code_text import CodeText, read_code
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote
from app.skills.skill_mappings import import_skills, language_skill

FILES_PER_SKILL = 3
CODE_PIECES_PER_SKILL = 6
"""Over all the repos: confidence is already high with two, and each piece sent to the
Evidence Agent costs about 400 tokens."""
MIN_LANGUAGE_LINES = 8
SHORT_QUOTE = 12
EXCERPT_LINES = 15
EXCERPT_CHARS = 900
EXCERPT_LINE_CHARS = 200

_WORD = re.compile(r"\w")
_DEFINITION = re.compile(
    r"\b(?:def|class|function|func|fun|fn|interface|struct|public|private|void)\b|=>"
)
_STARTS_DEFINITION = re.compile(r"(?:export |async |public |private )*(?:def|function|fun|func)\b")
_CONFIG_SUFFIXES = frozenset(
    {".yml", ".yaml", ".tf", ".conf", ".toml", ".json", ".ini", ".xml", ".cfg", ".properties"}
    | {".j2", ".htaccess", "", ".dockerfile", ".prisma"}
)
_TAGS = (".jsx", ".tsx", ".js")
_DIRECTIVE = re.compile(r"\{\{|\s(?:v-\w|[:@]\w+=|on:|bind:)|=?\{[#:@/]?\w|\{\(|^\s*@\w+\s*\(")
_PAGES = (".html", ".htm", ".php", ".vue", ".svelte")
_BOOTSTRAP_PACKAGE = re.compile(r"[\"-]bootstrap\"\s*:\s*\"[\^~\d]")
_BOOTSTRAP_FILE = re.compile(r"bootstrap[\w.@/-]{0,60}\.css", re.IGNORECASE)
_TOOL_SETTINGS = re.compile(r"\.config\.\w+$|\.d\.ts$")
"""`vite.config.ts`: written by a tool; it doesn't show the language."""


def find_in_code(repo: RepoInfo, index: SkillIndex, *, owned: bool, weight: float) -> list[Finding]:
    sources = [
        (file, read_code(file.path, file.content, file.language)) for file in repo.code_files
    ]
    facts = _facts(repo, sources)
    found: dict[str, list[tuple[Hit, Finding]]] = defaultdict(list)
    for file, source in sources:
        hits = _hits_in(file, source, facts, index)
        if not hits:
            continue
        shown = shown_lines(source)
        for hit in hits:
            finding = _finding(repo, file, source, shown, hit, owned=owned, weight=weight)
            if finding is not None:
                found[hit.skill_id].append((hit, finding))

    out: list[Finding] = []
    for in_files in found.values():
        in_files.sort(key=lambda pair: (_authored_order(pair[1]), -pair[0].uses))
        out += [finding for _, finding in in_files[:FILES_PER_SKILL]]
    return out


def limit_code_findings[K](findings: Mapping[K, list[Finding]]) -> dict[K, list[Finding]]:
    """At most `CODE_PIECES_PER_SKILL` `repo_code` findings per skill over all the sources:
    each repo's best one first, then each repo's second... The rest is untouched."""
    ranked: dict[str, list[tuple[int, int, int, Finding]]] = defaultdict(list)
    for source_number, in_source in enumerate(findings.values()):
        rank: dict[str, int] = defaultdict(int)
        for finding in in_source:
            if finding.type != "repo_code":
                continue
            [skill_id] = finding.skill_ids
            can_support = _authored_order(finding) + 3 * bool(finding.location["is_fork"])
            ranked[skill_id].append((can_support, rank[skill_id], source_number, finding))
            rank[skill_id] += 1
    kept: set[int] = set()
    for pieces in ranked.values():
        pieces.sort(key=lambda piece: piece[:3])
        kept |= {id(piece[3]) for piece in pieces[:CODE_PIECES_PER_SKILL]}
    return {
        key: [f for f in in_source if f.type != "repo_code" or id(f) in kept]
        for key, in_source in findings.items()
    }


def _authored_order(finding: Finding) -> int:
    return {True: 0, None: 1, False: 2}[finding.location["authored"]]


def _facts(repo: RepoInfo, sources: list[tuple[CodeFile, CodeText]]) -> RepoFacts:
    packages = "\n".join(
        f.content for f in repo.dependency_files if PurePosixPath(f.path).name == "package.json"
    )
    modules: set[str] = set()
    for _, source in sources:
        if source.path.endswith(".py"):  # a notebook can't be imported
            path = PurePosixPath(source.path)
            modules |= {path.stem, *path.parts[:-1]}
    has_tailwind = '"tailwindcss"' in packages or any(
        source.name.startswith("tailwind.config.") for _, source in sources
    )
    return RepoFacts(
        tailwind=has_tailwind and "bootstrap" not in packages,
        bootstrap=bool(_BOOTSTRAP_PACKAGE.search(packages))
        or any(
            source.suffix in _PAGES and _BOOTSTRAP_FILE.search(source.code) for _, source in sources
        ),
        react='"react"' in packages
        or any(i.package == "react" for _, source in sources for i in imports_of(source)),
        jest='"jest"' in packages,
        python_modules=frozenset(modules),
    )


# --- one file ----------------------------------------------------------------------------------


def _hits_in(file: CodeFile, source: CodeText, facts: RepoFacts, index: SkillIndex) -> list[Hit]:
    imports = imports_of(source)
    code = source.without([(i.start, i.end) for i in imports if i.family != "php"])
    from_imports = _import_hits(source, code, imports, facts)
    imported = {hit.skill_id for hit in from_imports}
    packages = {item.package for item in imports}
    hits = merged(
        [
            *from_imports,
            *signals_in(source, imported, facts),
            *routes_in(source, imported, packages),
            *services_in(source, packages),
        ]
    )

    language = language_skill(file.language, index) if file.language else None
    if language and language not in hits and not _TOOL_SETTINGS.search(source.name):
        lines = _language_lines(source, code)
        if len(lines) >= MIN_LANGUAGE_LINES:
            hits[language] = Hit(language, len(lines), _clearest(source, lines))
    return list(hits.values())


def _language_lines(source: CodeText, code: str) -> list[int]:
    """Lines of code, not of plain markup: HTML around `<?php ... ?>` isn't PHP. A line of a
    template with a directive or an expression (`v-if=`, `{{ total }}`) counts."""
    lines = code.split("\n")
    only_code = CodeText(source.path, code, code).without(source.markup).split("\n")
    has_tags = source.suffix in _TAGS
    opening = source.code.split("\n")
    return [
        n
        for n, (line, in_code) in enumerate(zip(lines, only_code, strict=True), start=1)
        if (_WORD.search(in_code) and not (has_tags and line.lstrip().startswith("<")))
        or opening[n - 1].strip() == "<?php"
        or (_WORD.search(line) and (source.markup or has_tags) and _DIRECTIVE.search(line))
    ]


def _import_hits(source: CodeText, code: str, imports: list[Import], facts: RepoFacts) -> list[Hit]:
    names: dict[str, set[str]] = defaultdict(set)
    where: dict[str, list[int]] = defaultdict(list)
    for item in imports:
        if item.family == "python" and item.package.split(".", 1)[0] in facts.python_modules:
            continue  # the repo's own module (or a relative import, whose first part is empty)
        known = import_skills(item.family, item.package)
        for skill_id in known.skill_ids if known else []:
            names[skill_id] |= set(item.names or (known.names if known else ()))
            where[skill_id].append(source.line_at(item.end))
            if item.family == "php":  # its other `use` lines may be traits, which are uses
                code = _without(code, item)
    hits = []
    for skill_id, imported in names.items():
        lines, used = _uses(source, code, imported)
        hits.append(
            Hit(skill_id, len(lines), _calls_first(source, lines), frozenset(used))
            if lines
            else Hit(skill_id, 0, where[skill_id])
        )
    return hits


def _without(code: str, item: Import) -> str:
    return code[: item.start] + " " * (item.end - item.start) + code[item.end :]


def _any_of(names: set[str]) -> str:
    return "(?:" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + ")"


def _uses(source: CodeText, code: str, names: set[str]) -> tuple[list[int], set[str]]:
    """The line of each use of these names, or of what is made from one of them; and all
    these names."""
    if not names:
        return [], set()
    made = re.compile(
        r"^[ \t]*(?:(?:export|const|let|var|final|val)[ \t]+){0,3}(\w{2,})[ \t]*"
        r"(?::[^=\n]{0,80})?=[ \t]*(?:await[ \t]+|new[ \t]+)?" + _any_of(names) + r"\b[\w.]*\(",
        re.MULTILINE,
    )
    everything = names | {m.group(1) for m in made.finditer(code)}
    used = re.compile(
        # Not `x.name`, not an assignment or argument called `name=`.
        r"(?<![\w$.])" + _any_of(everything) + r"(?![\w$])(?![ \t]{0,20}=(?![=>]))"
    )
    return [source.line_at(m.start()) for m in used.finditer(code)], everything


def _calls_first(source: CodeText, lines: list[int]) -> list[int]:
    """Decorators and calls say more than a type in a definition or a bare name, and a
    line that fits on its own more than `Column(`."""

    def order(n: int) -> tuple[int, bool]:
        line = source.lines[n - 1].strip()
        call = "(" in line and not _STARTS_DEFINITION.match(line)
        decorator = line.startswith("@")
        return 0 if decorator else 1 if call else 2, len(line) < 20 and not decorator

    return sorted(dict.fromkeys(lines), key=order)


def _clearest(source: CodeText, lines: list[int]) -> list[int]:
    """For a language: definitions first, then the longest lines that aren't endless."""
    code = source.code.split("\n")

    def order(n: int) -> tuple[bool, int]:
        length = len(source.lines[n - 1].strip())
        return not _DEFINITION.search(code[n - 1]), -length if length <= 160 else 0

    return sorted(lines, key=order)


# --- the finding ---------------------------------------------------------------------------------


def _finding(
    repo: RepoInfo,
    file: CodeFile,
    source: CodeText,
    shown: list[str],
    hit: Hit,
    *,
    owned: bool,
    weight: float,
) -> Finding | None:
    quoted = _quote(source, shown, hit)
    if quoted is None:
        return None
    line, use, text = quoted
    location: dict[str, Any] = {
        "repo": repo.full_name,
        "path": file.path,
        "lines": [line, line],
        "language": file.language,
        "owned": owned,
        "is_fork": repo.is_fork,
        "authored": file.authored,
        "uses": hit.uses,
        "excerpt": _excerpt(source, shown, use),
        "weight": weight,
        "url": _url(repo, file.path, None if source.is_notebook else line),
    }
    if source.is_notebook:
        del location["lines"]
    code = source.without([(i.start, i.end) for i in imports_of(source)])
    counted = "config_lines" if _is_config(source) else "code_lines"
    location[counted] = sum(1 for n in code.split("\n") if _WORD.search(n))
    not_the_tools = own_lines(source, code)
    if not_the_tools is not None:
        location["own_lines"] = not_the_tools
    return Finding(
        type="repo_code",
        quote=text if len(text) <= QUOTE_MAX_CHARS else cut_quote(text, text),
        location=location,
        language="other",
        skill_ids=[hit.skill_id],
    )


def _is_config(source: CodeText) -> bool:
    return source.suffix in _CONFIG_SUFFIXES


def _quote(source: CodeText, shown: list[str], hit: Hit) -> tuple[int, int, str] | None:
    """The line quoted, the line of the use (for the excerpt), and the quote, which is exactly
    in the file. A use with nothing hidden, else the start of one that names the skill, else
    the import it needs, else any part of a use."""
    exact = [(n, quotable(shown[n - 1], source.lines[n - 1])) for n in hit.lines]
    found = [(n, n, text) for n, text in exact if text]
    if found:  # `select` alone on its line says little
        return next((f for f in found if len(f[2]) >= SHORT_QUOTE), found[0])
    for n in hit.lines:
        text = fragment(shown[n - 1], source.lines[n - 1])
        if text and (not hit.names or hit.names & set(re.findall(r"[\w$]+", text))):
            return n, n, text
    if hit.lines:
        for n in _import_lines(source, hit):
            text = quotable(shown[n - 1], source.lines[n - 1])
            if text:
                return n, hit.lines[0], text
    for n in hit.lines:
        text = any_part(shown[n - 1], source.lines[n - 1])
        if text:
            return n, n, text
    return None


def _import_lines(source: CodeText, hit: Hit) -> list[int]:
    """The imports of a known package: of the skill itself first, then of a name in the line
    that uses it, then one that doesn't list its names (C#'s `using`)."""
    words = set(re.findall(r"\w+", source.lines[hit.lines[0] - 1]))
    ranked = []
    for item in imports_of(source):
        known = import_skills(item.family, item.package)
        if known and (words & set(item.names) or not item.names):
            rank = 0 if hit.skill_id in known.skill_ids else 1 if item.names else 2
            ranked.append((rank, source.line_at(item.end)))
    return [n for _, n in sorted(ranked)]


def _excerpt(source: CodeText, shown_lines: list[str], line: int) -> str:
    """The line with those around it, nearest first, within both limits. Lines that were only
    a comment are left out."""
    kept = [n for n, text in enumerate(shown_lines, 1) if text or not source.lines[n - 1].strip()]

    def shown(i: int) -> str:
        text = shown_lines[kept[i - 1] - 1]
        return text if len(text) <= EXCERPT_LINE_CHARS else text[:EXCERPT_LINE_CHARS] + HIDDEN

    line = bisect_right(kept, line)
    first = last = line
    parts = [shown(line)]
    room = EXCERPT_CHARS - len(parts[0])
    after = True  # one below, one above, and so on
    while len(parts) < EXCERPT_LINES:
        if after and last == len(kept) or not after and first == 1:
            after = not after
            if after and last == len(kept) or not after and first == 1:
                break
        text = shown(last + 1 if after else first - 1)
        room -= len(text) + 1
        if room < 0:
            break
        if after:
            last += 1
            parts.append(text)
        else:
            first -= 1
            parts.insert(0, text)
        after = not after
    return "\n".join(parts).strip("\n")


def _url(repo: RepoInfo, path: str, line: int | None) -> str:
    where = "/".join(url_quote(p) for p in (repo.full_name, "blob", repo.default_branch or "HEAD"))
    page = f"https://github.com/{where}/{url_quote(path)}"
    return page if line is None else f"{page}#L{line}-L{line}"
