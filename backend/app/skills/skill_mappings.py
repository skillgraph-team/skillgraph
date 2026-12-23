"""Names used in repos that mean a skill on the list (M4.3, M18.3), from three small files
in app/skills/data/: `packages.csv` (dependency files), `github_languages.csv` (GitHub's
language names) and `imports.csv` (what source code imports).

- `package_skill`, `language_skill`: the mapping file first, then the skill index.
- `import_skills`: the mapping files only, never the index. An import name can be an
  ordinary word or one of the repo's own modules, and a wrong skill is worse than a
  missing one. The longest entry wins: `google.cloud.bigquery` before `google.cloud`.
"""

import csv
import re
from functools import cache

from pydantic import BaseModel

from app.skills.index import SkillIndex
from app.skills.taxonomy import DATA_DIR

_SEPARATOR = re.compile(r"[./\\]")


class ImportSkills(BaseModel):
    """What one line of `imports.csv` says."""

    skill_ids: list[str]
    names: tuple[str, ...]
    """Names the package brings in, for languages whose import doesn't list them (C#,
    Dart, Java's `import x.*`)."""


@cache
def _mapping(file_name: str, key: str) -> dict[str, str]:
    with (DATA_DIR / file_name).open(encoding="utf-8", newline="") as f:
        return {row[key]: row["skill_id"] for row in csv.DictReader(f)}


@cache
def _imports() -> dict[tuple[str, str], ImportSkills]:
    with (DATA_DIR / "imports.csv").open(encoding="utf-8", newline="") as f:
        return {
            (row["family"], row["import"]): ImportSkills(
                skill_ids=row["skill_ids"].split(), names=tuple(row["names"].split())
            )
            for row in csv.DictReader(f)
        }


def _mapped_package(name: str) -> str | None:
    mapping = _mapping("packages.csv", "package")
    if name in mapping:
        return mapping[name]
    prefixes = sorted((p for p in mapping if p.endswith("*")), key=len, reverse=True)
    for prefix in prefixes:
        if name.startswith(prefix[:-1]):
            return mapping[prefix]
    return None


def package_skill(package: str, index: SkillIndex) -> str | None:
    name = package.lower().replace("_", "-")
    mapped = _mapped_package(name)
    if mapped is not None or name.startswith("@"):
        return mapped
    return index.resolve(name)


def language_skill(language: str, index: SkillIndex) -> str | None:
    return _mapping("github_languages.csv", "language").get(language) or index.resolve(language)


def import_skills(family: str, package: str) -> ImportSkills | None:
    """`family`: the import style, as in imports.csv ("python", "javascript"...)."""
    known = _imports()
    ends = [m.start() for m in _SEPARATOR.finditer(package)]
    for end in [len(package), *reversed(ends)]:
        found = known.get((family, package[:end]))
        if found is not None:
            return found
    if family == "javascript":  # npm names in code are the ones in package.json
        parts = package.split("/")
        name = "/".join(parts[:2]) if package.startswith("@") else parts[0]
        skill_id = _mapped_package(name)
        if skill_id is not None:
            return ImportSkills(skill_ids=[skill_id], names=())
    return None
