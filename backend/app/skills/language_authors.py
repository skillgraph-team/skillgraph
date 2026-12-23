"""Did only other people write a language in the student's repo (M18.9)? GitHub's language
share counts everyone's code, so in a shared repo it can be a teammate's.

`only_others_wrote(repo, skill_id, index)` is True when the import has files of that language
and the student wrote in none of them. It's False when that isn't sure: no files of the
language, a file GitHub can't say about (`authored` is None), files nobody checked or commits
linked to no account (`RepoInfo.unread_languages`), because the student may have written those.
An unread notebook can hold any language.
"""

from app.ingestion.code_files import NOTEBOOK, config_language
from app.ingestion.github_repos import CodeFile, RepoInfo
from app.skills.index import SkillIndex
from app.skills.skill_mappings import language_skill


def only_others_wrote(repo: RepoInfo, skill_id: str, index: SkillIndex) -> bool:
    unread = repo.unread_languages
    if unread is None or NOTEBOOK in unread:
        return False
    if any(language_skill(name, index) == skill_id for name in unread):
        return False
    authored = [
        file.authored
        for file in repo.code_files
        if any(language_skill(name, index) == skill_id for name in _languages_of(file))
    ]
    return bool(authored) and all(wrote is False for wrote in authored)


def _languages_of(file: CodeFile) -> list[str]:
    """GitHub's names. A notebook counts for the language inside and for notebooks; a
    configuration file is stored without a language."""
    notebook = NOTEBOOK if file.path.lower().endswith(".ipynb") else None
    names = (file.language or config_language(file.path), notebook)
    return [name for name in names if name]
