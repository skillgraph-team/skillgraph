"""Checks SkillGraph with real people who agreed to it (M18.6): they say whether each skill
is right, and whether they could explain it.

    cd backend && uv run python -m eval.people make --id a1 --cv <file> --github <username>
        [--repo owner/name]    (a team repo on someone else's account; repeat for more)
    (the person fills in the last two columns, and the rows marked "missing")
    cd backend && uv run python -m eval.people score

`make` reads the CV (PDF or Word) and the public GitHub repos with the app's own functions,
runs the rules, and writes the sheet to eval/data/private/people/<id>.csv, a folder git
ignores (D-013). The CV isn't copied, and the saved GitHub answers are deleted at the end.
`--id` is a code that must not say who the person is.

`score` reads every filled-in sheet and writes only totals to eval/results/people.md: no
name, code, username, quote or skill. With fewer than 3 people a total could tell who
answered what, so it's only shown on the screen.

**Could you explain it?** measures the limit SkillGraph states openly (D-048): code shows
that a project uses a skill, not that the person understands it.
"""

import argparse
import re
import sys
import tempfile
import uuid
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel

from app.config import get_settings
from app.ingestion.cv_text import CvFileError, read_cv
from app.ingestion.github_client import GitHubClient, GitHubError
from app.ingestion.github_repos import fetch_repo, fetch_repos
from app.ingestion.language import detect_language
from app.skills.code_finder import limit_code_findings
from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.judge import judge
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy
from eval.people_sheet import MISSING, SheetError, SheetRow, read_sheet, write_sheet
from eval.profiles import DATA_DIR

PEOPLE_DIR = DATA_DIR / "private" / "people"
RESULTS_DIR = Path(__file__).parent / "results"
BLANK_ROWS = 8
MIN_PEOPLE = 3
BASIS_PIECES = 4
STATUSES = ("demonstrated", "claimed", "unverified")
_CODE = re.compile(r"[a-z0-9]{1,12}")


# --- make ----------------------------------------------------------------------------------------


def make_sheet(
    *,
    code: str,
    cv: Path,
    username: str,
    client: GitHubClient,
    max_repos: int,
    team_repos: Sequence[str] = (),
    folder: Path = PEOPLE_DIR,
    today: date | None = None,
) -> Path:
    if not _CODE.fullmatch(code) or code == username.lower():
        raise SheetError("--id must be a code of 1 to 12 small letters and digits, like a1")
    path = folder / f"{code}.csv"
    if path.exists():
        raise SheetError(f"{path} already exists and may be filled in: use another --id")
    text = read_cv(cv.read_bytes()).text
    repos = fetch_repos(client, username, max_repos=max_repos)
    own = {repo.full_name.lower() for repo in repos}
    names = dict.fromkeys(name for name in team_repos if name.lower() not in own)
    repos += [fetch_repo(client, username, name) for name in names]

    index = SkillIndex.from_csv()
    today = today or datetime.now(UTC).date()
    findings: dict[uuid.UUID, list[Finding]] = {
        uuid.uuid4(): find_in_cv(text, index, cv_language=detect_language(text))
    }
    for repo in repos:
        findings[uuid.uuid4()] = find_in_repo(repo, index, github_username=username, today=today)
    rows = sheet_rows(limit_code_findings(findings))
    write_sheet(path, rows + [SheetRow(skill="", skillgraph_says=MISSING)] * BLANK_ROWS)
    return path


def sheet_rows(findings: dict[uuid.UUID, list[Finding]]) -> list[SheetRow]:
    """One row per skill, the best backed first."""
    links: dict[str, list[tuple[Link, Finding]]] = {}
    for source_id, in_source in findings.items():
        for finding in in_source:
            judged = judge(finding.type, finding.quote, finding.location)
            link = Link(
                evidence_id=str(uuid.uuid4()),
                source_id=str(source_id),
                type=finding.type,
                judgement=judged.judgement,
                reason_code=judged.reason_code,
                location=finding.location,
            )
            for skill_id in finding.skill_ids:
                links.setdefault(skill_id, []).append((link, finding))

    names = {s.id: s.name_en for s in read_taxonomy().skills}
    rows = []
    for skill_id, of_skill in links.items():
        result = compute([link for link, _ in of_skill])
        of_skill.sort(key=lambda pair: pair[0].judgement != "supports")
        basis = list(dict.fromkeys(_basis(link, finding) for link, finding in of_skill))
        in_code = any(k.type == "repo_code" and k.judgement == "supports" for k, _ in of_skill)
        rows.append(
            SheetRow(
                skill=names[skill_id],
                skillgraph_says=f"{result.status} ({result.confidence})",
                basis="; ".join(basis[:BASIS_PIECES]),
                in_code="yes" if in_code else "no",
            )
        )
    order = {status: n for n, status in enumerate(STATUSES)}
    return sorted(rows, key=lambda r: (order[_status(r)], r.skill.lower()))


def _basis(link: Link, finding: Finding) -> str:
    """Where it comes from, in a few words the person can check."""
    place = finding.location
    repo = str(place.get("repo", "")).rsplit("/", 1)[-1]
    if link.type == "repo_code":
        text = f"code: {repo}/{place['path']} line {place['lines'][0]}"
    elif link.type == "repo_language":
        text = f"GitHub: {finding.quote} of {repo}"
    elif link.type == "repo_dependency":
        text = f"package list: {repo}/{place['path']}"
    elif link.type == "repo_readme":
        text = f"README or topics of {repo}"
    else:
        text = "CV: " + link.type.removeprefix("cv_").replace("_", " ")
    return text if link.judgement == "supports" else f"{text} (weak)"


def _status(row: SheetRow) -> str:
    return row.skillgraph_says.split(" ", 1)[0]


# --- score ---------------------------------------------------------------------------------------


class Answers(BaseModel):
    yes: int = 0
    partly: int = 0
    no: int = 0

    @classmethod
    def of(cls, rows: list[SheetRow]) -> "Answers":
        counts = Counter(row.right for row in rows)
        return cls(yes=counts["yes"], partly=counts["partly"], no=counts["no"])


class Totals(BaseModel):
    people: int
    skills: int
    answered: int
    right: Answers
    by_status: dict[str, Answers]
    missing: int
    code_asked: int
    """Skills shown in code for which the person said whether they could explain them."""
    code_not_explained: int


def totals(sheets: list[list[SheetRow]]) -> Totals:
    rows = [row for sheet in sheets for row in sheet]
    found = [row for row in rows if row.skillgraph_says != MISSING]
    in_code = [row for row in found if row.in_code == "yes" and row.explain]
    return Totals(
        people=len(sheets),
        skills=len(found),
        answered=sum(row.right != "" for row in found),
        right=Answers.of(found),
        by_status={s: Answers.of([r for r in found if _status(r) == s]) for s in STATUSES},
        missing=sum(row.skillgraph_says == MISSING and row.skill != "" for row in rows),
        code_asked=len(in_code),
        code_not_explained=sum(row.explain == "no" for row in in_code),
    )


def markdown(t: Totals) -> str:
    lines = [
        "# Checked by real people (M18.6)",
        "",
        f"{t.people} {'person' if t.people == 1 else 'people'}, {t.skills} skills found by the "
        f"rules, {t.answered} of them answered. Totals only (D-013).",
        "",
        "| SkillGraph says | Right | Partly | Wrong |",
        "|---|---|---|---|",
        *(f"| {s} | {a.yes} | {a.partly} | {a.no} |" for s, a in t.by_status.items()),
        f"| all | {t.right.yes} | {t.right.partly} | {t.right.no} |",
        "",
        f"Skills they have and SkillGraph missed: {t.missing}.",
        "",
        f"**Shown in their code, but they couldn't explain it: {t.code_not_explained} of "
        f"{t.code_asked}.** Code shows that a project uses a skill, not that the person "
        "understands it (D-048).",
    ]
    return "\n".join(lines) + "\n"


# --- the command ---------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.people", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make", help="write a check sheet for one person")
    make.add_argument("--id", required=True, help="a code that doesn't say who it is")
    make.add_argument("--cv", type=Path, required=True)
    make.add_argument("--github", required=True, metavar="USERNAME")
    make.add_argument("--repo", action="append", default=[], metavar="OWNER/NAME")
    scored = commands.add_parser("score", help="add up the filled-in sheets")
    scored.add_argument("--folder", type=Path, default=PEOPLE_DIR)
    scored.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    try:
        return _make(args) if args.command == "make" else _score(args.folder, args.out)
    except SheetError as error:
        print(error, file=sys.stderr)
    except (CvFileError, GitHubError) as error:
        print(f"Could not read the CV or GitHub: {error.code}", file=sys.stderr)
    return 1


def _make(args: argparse.Namespace) -> int:
    settings = get_settings()
    token = settings.github_token.get_secret_value() if settings.github_token else None
    with (
        tempfile.TemporaryDirectory() as cache,  # nothing about the person stays behind
        httpx.Client(
            base_url=settings.github_api_url, headers={"User-Agent": "skillgraph"}
        ) as http,
    ):
        client = GitHubClient(http, cache_dir=Path(cache), cache_seconds=0, token=token)
        path = make_sheet(
            code=args.id,
            cv=args.cv,
            username=args.github,
            client=client,
            max_repos=settings.github_max_repos,
            team_repos=args.repo,
        )
    print(f"Written: {path}")
    return 0


def _score(folder: Path, out: Path) -> int:
    sheets = [read_sheet(path) for path in sorted(folder.glob("*.csv"))]
    filled = [rows for rows in sheets if any(row.right for row in rows)]
    if not filled:
        print(f"No filled-in sheet in {folder}", file=sys.stderr)
        return 1
    text = markdown(totals(filled))
    if len(filled) < MIN_PEOPLE:
        print(f"{text}\nNot saved: {MIN_PEOPLE} people are needed", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    (out / "people.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
