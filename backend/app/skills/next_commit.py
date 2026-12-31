"""Your next commit (M19.1, D-052): one small change to a repository the student already
has, and the internships it helps with. Fixed rules, no AI, no database.
The design: docs/design/next-commit.md.

    found = next_commit(repos, postings, skip=..., parents=parents_of(relations))
    found.change        # "docker": the text's key on the screen
    found.source_id     # the repository
    found.posting_ids   # the postings where it closes a gap, those that require it first

How it works, step by step:
1. The changes are the lines of `data/repo_changes.csv`, smallest first: the skill the
   change shows, the languages and frameworks it fits, and the skills that mean the
   repository already has it (or something that does the same job).
2. A change whose skill is in `skip` is left out.
3. It helps a posting if it closes one of its gaps: its skill, or a broader one it covers,
   as in matching (`self_and_ancestors`). A posting counts once.
4. Its repository: the first that fits, the student's own before a team's, then by weight.
5. The best change: required by the most postings, then named by the most, then the file's
   order.
"""

import csv
from collections.abc import Collection, Mapping, Sequence
from functools import cache
from typing import NamedTuple

from pydantic import BaseModel

from app.ingestion.github_repos import RepoInfo
from app.skills.posting_match import self_and_ancestors
from app.skills.taxonomy import DATA_DIR

MAIN_LANGUAGE_SHARE = 30.0
"""In %: a change is suggested only for a language the repository is really written in."""


class Change(NamedTuple):
    change: str
    skill_id: str
    languages: frozenset[str]
    """GitHub's names; one of them must be a main language of the repository."""
    needs: frozenset[str]
    """Skills; the repository must use one of them. Empty: none needed."""
    already: frozenset[str]
    """Skills; with one of them the repository doesn't need the change."""


class StudentRepo(BaseModel):
    source_id: str
    language_shares: dict[str, float]
    skills: frozenset[str]
    """What its code, packages and languages show, whoever wrote them."""
    owned: bool
    weight: float


class PostingGaps(BaseModel):
    posting_id: str
    required: frozenset[str]
    nice: frozenset[str]


class NextCommit(BaseModel):
    change: str
    skill_id: str
    source_id: str
    posting_ids: list[str]
    """Those that require it first, otherwise in the order given."""
    required: int
    """How many of them require it."""


@cache
def read_changes() -> tuple[Change, ...]:
    with (DATA_DIR / "repo_changes.csv").open(encoding="utf-8", newline="") as f:
        return tuple(
            Change(
                change=row["change"],
                skill_id=row["skill_id"],
                languages=frozenset(row["languages"].split()),
                needs=frozenset(row["needs"].split()),
                already=frozenset(row["already"].split()),
            )
            for row in csv.DictReader(f)
        )


def may_change(repo: RepoInfo) -> bool:
    """Not a fork, not archived, and the student has commits in it (or GitHub can't say)."""
    if repo.is_fork or repo.is_archived:
        return False
    commits = repo.commits
    return commits is None or commits.total == 0 or commits.by_user > 0


def next_commit(
    repos: Sequence[StudentRepo],
    postings: Sequence[PostingGaps],
    *,
    skip: Collection[str],
    parents: Mapping[str, set[str]],
) -> NextCommit | None:
    """`skip`: skills the student's code already shows, or that they hid or disputed."""
    in_order = sorted(repos, key=lambda r: (not r.owned, -r.weight, r.source_id))
    best: NextCommit | None = None
    for change in read_changes():
        if change.skill_id in skip:
            continue
        repo = next((r for r in in_order if _fits(change, r)), None)
        if repo is None:
            continue
        covered = self_and_ancestors(change.skill_id, parents)
        required = [p.posting_id for p in postings if covered & p.required]
        nice = [p.posting_id for p in postings if covered & p.nice and not covered & p.required]
        found = NextCommit(
            change=change.change,
            skill_id=change.skill_id,
            source_id=repo.source_id,
            posting_ids=[*required, *nice],
            required=len(required),
        )
        if found.posting_ids and (best is None or _helps(found) > _helps(best)):
            best = found
    return best


def _helps(found: NextCommit) -> tuple[int, int]:
    return (found.required, len(found.posting_ids))


def _fits(change: Change, repo: StudentRepo) -> bool:
    main = {name for name, share in repo.language_shares.items() if share >= MAIN_LANGUAGE_SHARE}
    return (
        bool(change.languages & main)
        and (not change.needs or bool(change.needs & repo.skills))
        and not change.already & repo.skills
    )
