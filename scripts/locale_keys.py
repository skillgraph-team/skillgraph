"""Adds, updates, reads or deletes one interface text in all three locale files at once, and
checks they have the same keys, without opening the big JSON files
(frontend/src/locales/{en,fr,ar}.json).

    python scripts/locale_keys.py set errors.not_allowed \\
        --en "You can't do that." --fr "Vous ne pouvez pas faire cela." --ar "لا يمكن القيام بذلك."
    python scripts/locale_keys.py get errors.not_allowed
    python scripts/locale_keys.py delete errors.not_allowed
    python scripts/locale_keys.py check

Keys are dotted paths (`self_test.title`). A new key goes at the end of its parent; an
existing one keeps its place. French text gets the narrow no-break space (U+202F) before
`? ! : ;` and inside « », outside `code` and {{placeholders}}, as the frontend's tests
require. `check` exits with 1 and lists keys missing from fr or ar (or extra in them).
Files are written as UTF-8, 2-space indent, LF, like before.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

LOCALES = Path(__file__).resolve().parents[1] / "frontend" / "src" / "locales"
LANGUAGES = ("en", "fr", "ar")
NNBSP = " "


def load(language: str) -> dict[str, Any]:
    return json.loads((LOCALES / f"{language}.json").read_text(encoding="utf-8"))


def save(language: str, data: dict[str, Any]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    (LOCALES / f"{language}.json").write_text(text, encoding="utf-8", newline="\n")


def french_spacing(text: str) -> str:
    parts = re.split(r"(`[^`]*`|\{\{[^}]*\}\})", text)
    for i in range(0, len(parts), 2):
        part = re.sub(r"[  ]([?!:;»])", NNBSP + r"\1", parts[i])
        parts[i] = re.sub(r"«[  ]", "«" + NNBSP, part)
    return "".join(parts)


def keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    out: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}{key}"
        out |= keys(value, path + ".") if isinstance(value, dict) else {path}
    return out


def parent_of(data: dict[str, Any], path: str, *, create: bool) -> tuple[dict[str, Any], str]:
    *parents, last = path.split(".")
    node = data
    for part in parents:
        if part not in node:
            if not create:
                raise KeyError(path)
            node[part] = {}
        node = node[part]
        if not isinstance(node, dict):
            raise KeyError(f"{path}: {part} is a text, not a group")
    return node, last


def prune(data: dict[str, Any]) -> None:
    """Drop groups left empty by a delete."""
    for key in list(data):
        if isinstance(data[key], dict):
            prune(data[key])
            if not data[key]:
                del data[key]


def check() -> list[str]:
    reference = keys(load("en"))
    problems = []
    for language in LANGUAGES[1:]:
        found = keys(load(language))
        problems += [f"{language}: missing {k}" for k in sorted(reference - found)]
        problems += [f"{language}: extra {k}" for k in sorted(found - reference)]
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    setting = sub.add_parser("set", help="add or update a key in all three files")
    setting.add_argument("key")
    for language in LANGUAGES:
        setting.add_argument(f"--{language}", required=True)
    sub.add_parser("get").add_argument("key")
    sub.add_parser("delete").add_argument("key")
    sub.add_parser("check")
    args = parser.parse_args()

    if args.cmd == "set":
        for language in LANGUAGES:
            data = load(language)
            node, last = parent_of(data, args.key, create=True)
            text = getattr(args, language)
            node[last] = french_spacing(text) if language == "fr" else text
            save(language, data)
    elif args.cmd == "get":
        for language in LANGUAGES:
            node, last = parent_of(load(language), args.key, create=False)
            print(f"{language}: {node.get(last)}")
    elif args.cmd == "delete":
        for language in LANGUAGES:
            data = load(language)
            node, last = parent_of(data, args.key, create=False)
            node.pop(last, None)
            prune(data)
            save(language, data)
    problems = check()
    for problem in problems:
        print(problem)
    if args.cmd == "check" and not problems:
        print("en, fr and ar have the same keys")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
