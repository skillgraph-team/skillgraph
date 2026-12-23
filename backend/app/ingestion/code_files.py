"""Chooses which code files of a repo we read (M18.2, D-048). Pure functions, no network.

    choose_code_files(tree, languages)   # [ChosenFile(path, language), ...], best first
    looks_generated(text)                # checked once the file is downloaded
    unread_languages(tree, languages, read)   # languages with files we didn't choose or check

`tree` is GitHub's file list (`/git/trees`), `languages` the bytes of code per language.
At most MAX_CODE_FILES are chosen, always the same ones for the same repo:

1. **Left out:** installed or generated folders, minified, generated and migration files,
   links to other files, files over MAX_BYTES or almost empty, and every type we don't
   know (images, lock files, HTML and CSS: the language shares cover those two).
2. **Configuration files** (Dockerfile, CI, Terraform...; config_files.py) get one place for
   each kind, up to MAX_CONFIG_FILES, and more only when there is too little source code.
3. **Source files** share the other places by language: one each, then in proportion to the
   repo's code. Within a language, each next file comes from a role (routes, models, tests...)
   and a folder used least so far, so that different frameworks show up. More than
   MAX_TEST_FILES tests only when nothing else is left. Notebooks count as one more
   language; the caller finds out which one is inside (notebooks.py).
"""

import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from app.ingestion.config_files import KINDS, chart_folders, config_kind
from app.ingestion.github_client import RAW_MAX_BYTES
from app.ingestion.languages import LANGUAGES

MAX_CODE_FILES = 12
MAX_CONFIG_FILES = 3
MAX_TEST_FILES = 2
MIN_BYTES = 50
MAX_BYTES = 60_000
NOTEBOOK = "Jupyter Notebook"
"""GitHub's name for them. They hold their outputs too, so they may be larger: up to
RAW_MAX_BYTES, the most we download of a file."""
SMALL_BYTES = 400
"""Source files under this are chosen only when nothing better is left."""
MAX_MEAN_LINE = 300
"""Longer lines on average: the file is minified or data, not written by hand."""

SKIPPED_FOLDERS = frozenset(
    {"node_modules", "vendor", ".venv", "venv", "env", "site-packages", "dist", "build"}
)
_SKIPPED_FOR_CODE = SKIPPED_FOLDERS | {
    *("__pycache__", ".next", ".nuxt", ".dart_tool", "bower_components", "pods", "obj"),
    *("target", "out", "coverage", "generated", "__generated__", "third_party", ".git"),
    *(".ipynb_checkpoints", "dbt_packages"),
}

_GENERATED_NAME = re.compile(
    r"([.-]min\.|\.bundle\.|\.chunk\.|\.generated\.|\.d\.ts$|_pb2(_grpc)?\.py$|\.pb\.|\.g\.dart$"
    r"|\.freezed\.dart$|\.designer\.cs$|\.g\.cs$|^(jquery|bootstrap|popper)[.\d-].*js$)",
    re.IGNORECASE,
)
_GENERATED_HEADER = re.compile(
    r"@generated\b|\b(auto-?\s?)?generated (by|from|file|code)\b|\bdo not edit\b", re.IGNORECASE
)
_LOW_VALUE_NAME = re.compile(
    r"(^(__init__|setup|manage|conftest|gulpfile|gruntfile)\.|\.config\.|\.conf\.js$|^\.)",
    re.IGNORECASE,
)

ROLES = {
    "test": ("test", "tests", "spec", "specs"),
    "web": ("route", "routes", "router", "routers", "controller", "controllers", "view", "views")
    + ("api", "handler", "handlers", "endpoint", "endpoints", "resolver", "resolvers"),
    "data": ("model", "models", "entity", "entities", "schema", "schemas", "db", "database")
    + ("repository", "repositories", "dao", "queries"),
    "screen": ("component", "components", "page", "pages", "screen", "screens", "widget")
    + ("widgets", "hooks", "store"),
    "logic": ("service", "services", "core", "domain", "usecase", "usecases", "auth"),
    "start": ("main", "app", "index", "server", "program", "settings"),
}
_ROLE_OF = {word: role for role, words in ROLES.items() for word in words}


_CONFIG_WEIGHTS = {kind: 100 - place for place, kind in enumerate(KINDS)}
"""In the order of KINDS, and close to each other so that second files are spread too."""


@dataclass(frozen=True)
class ChosenFile:
    path: str
    language: str | None
    """None: a configuration file."""


@dataclass(frozen=True)
class _Candidate:
    path: str
    kind: str
    """The language of a source file, or the kind of configuration file."""
    size: int
    role: str
    folder: str
    dull: bool
    """Says little: tiny source code, a tool's own setup file, a chart's name and version."""


def choose_code_files(tree: list[dict[str, Any]], languages: dict[str, int]) -> list[ChosenFile]:
    sources: list[_Candidate] = []
    configs: list[_Candidate] = []
    charts = chart_folders(PurePosixPath(entry["path"]) for entry in tree)
    for entry in tree:
        path = PurePosixPath(entry["path"])
        size = entry.get("size", MIN_BYTES)
        if not _readable(entry, path, size):
            continue
        config = config_kind(path, charts)
        kind = config.name if config else _language(path, languages)
        if kind is not None:
            small = size < SMALL_BYTES or bool(_LOW_VALUE_NAME.search(path.name))
            dull = config.dull if config else small
            found = _Candidate(entry["path"], kind, size, _role(path), str(path.parent), dull)
            (configs if config else sources).append(found)

    kept_for_config = min(MAX_CONFIG_FILES, len({config.kind for config in configs}))
    code = _spread(sources, _weights(languages), MAX_CODE_FILES - kept_for_config)
    settings = _spread(configs, _CONFIG_WEIGHTS, MAX_CODE_FILES - len(code))
    chosen = [ChosenFile(c.path, c.kind) for c in code]
    # After every third source file, so a caller that stops early still sees some of both.
    for number, config_file in enumerate(settings):
        chosen.insert(3 + 4 * number, ChosenFile(config_file.path, None))
    return chosen


_CONFIG_LANGUAGES = {"docker": "Dockerfile", "terraform": "HCL"}


def config_language(path: str) -> str | None:
    """GitHub's language name for a configuration file, for the kinds it counts as code."""
    kind = config_kind(PurePosixPath(path), frozenset())
    return _CONFIG_LANGUAGES.get(kind.name) if kind else None


def unread_languages(
    tree: list[dict[str, Any]], languages: dict[str, int], read: Collection[str]
) -> list[str]:
    """The languages with a hand-written file that isn't in `read` (paths), or with more code,
    by GitHub's count, than the files we recognise: who wrote those is unknown (M18.9)."""
    unread = set()
    known: Counter[str] = Counter()
    for entry in tree:
        path = PurePosixPath(entry["path"])
        language = config_language(entry["path"]) or _language(path, languages)
        if language is None or entry.get("type") != "blob":
            continue
        size = entry.get("size", 0)
        known[language] += size
        # Too large to read is still written by someone.
        if entry["path"] not in read and _readable(entry, path, min(size, MAX_BYTES)):
            unread.add(language)
    unread |= {name for name, size in languages.items() if size > known[name]}
    return sorted(unread)


def _weights(languages: dict[str, int]) -> dict[str, int]:
    """Bytes per language. A notebook's bytes are mostly its outputs, so notebooks weigh at
    most as much as the repo's biggest other language."""
    others = [size for name, size in languages.items() if name != NOTEBOOK]
    if NOTEBOOK not in languages or not others:
        return languages
    return {**languages, NOTEBOOK: min(languages[NOTEBOOK], max(others))}


def looks_generated(text: str) -> bool:
    """A tool wrote it: its first lines say so, or its lines are far too long."""
    if _GENERATED_HEADER.search("\n".join(text.splitlines()[:5])):
        return True
    return len(text) / (text.count("\n") + 1) > MAX_MEAN_LINE


def _readable(entry: dict[str, Any], path: PurePosixPath, size: int) -> bool:
    if entry.get("type") != "blob" or entry.get("mode") == "120000":  # a link to another file
        return False
    limit = RAW_MAX_BYTES if path.suffix.lower() == ".ipynb" else MAX_BYTES
    if not MIN_BYTES <= size <= limit or _GENERATED_NAME.search(path.name):
        return False
    folders = [folder.lower() for folder in path.parts[:-1]]
    return not _SKIPPED_FOR_CODE.intersection(folders) and not _is_migration(path, folders)


def _is_migration(path: PurePosixPath, folders: list[str]) -> bool:
    """Written by a tool (Django, Alembic, Entity Framework, Prisma, Drizzle), not Laravel's."""
    if path.name == "migration.sql" or ("drizzle" in folders and path.suffix == ".sql"):
        return True
    made_by_tool = "migrations" in folders or folders[-2:] == ["alembic", "versions"]
    return made_by_tool and path.suffix in (".py", ".cs")


def _language(path: PurePosixPath, languages: dict[str, int]) -> str | None:
    suffix = path.suffix.lower()
    if suffix == ".ipynb":
        return NOTEBOOK
    if suffix == ".h":
        return "C++" if languages.get("C++", 0) > languages.get("C", 0) else "C"
    if suffix == ".m":
        return next((name for name in ("MATLAB", "Objective-C") if name in languages), None)
    return LANGUAGES.get(suffix)


def _role(path: PurePosixPath) -> str:
    """A test if any part of the path says so ("app.test.ts"). Otherwise from the file's
    name first, then its folders, nearest first."""
    parts = (path.stem, *reversed(path.parts[:-1]))
    split = [re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", part).lower() for part in parts]
    words = [word for part in split for word in re.split(r"[^a-z0-9]+", part)]
    roles = [_ROLE_OF[word] for word in words if word in _ROLE_OF]
    return "test" if "test" in roles else next(iter(roles), "other")


def _spread(candidates: list[_Candidate], weights: dict[str, int], places: int) -> list[_Candidate]:
    """Fill the places one by one. Next kind: one not used yet, else the one with the most
    code per file already chosen. Then the best file of that kind."""
    left: dict[str, list[_Candidate]] = {}
    for candidate in candidates:
        left.setdefault(candidate.kind, []).append(candidate)
    chosen: list[_Candidate] = []
    kinds: Counter[str] = Counter()
    roles: Counter[str] = Counter()
    folders: Counter[str] = Counter()

    def turn(kind: str) -> tuple[bool, float, str]:
        return kinds[kind] > 0, -weights.get(kind, 0) / (kinds[kind] + 1), kind

    def rank(file: _Candidate) -> tuple[bool, int, int, int, str]:
        last = file.dull or (file.role == "test" and roles["test"] >= MAX_TEST_FILES)
        used = roles[file.role] + folders[file.folder]
        # Bigger says more, in steps of 2 kB up to the 20 kB we keep of a file.
        return (
            last,
            used + (file.role == "test"),
            -min(file.size // 2_000, 10),
            file.path.count("/"),
            file.path,
        )

    while left and len(chosen) < places:
        kind = min(left, key=turn)
        best = min(left[kind], key=rank)
        left[kind].remove(best)
        if not left[kind]:
            del left[kind]
        chosen.append(best)
        kinds[kind] += 1
        roles[best.role] += 1
        folders[best.folder] += 1
    return chosen
