"""Simulated students whose truth is known (M18.9): does the check of the CV against the
code tell real work from false claims?

    cd backend && uv run python -m eval.students --system rules
    cd backend && LLM_MODE=live uv run python -m eval.students --system agents --pace 4

Each file in eval/data/students/ says what one student really knows, decided before the CV
was written (`truth`, one `Kind` per skill; the README there). The app's own code reads the
CV and the repos, then `code_check` (the comparison on the Skills page) and the status
rules give each skill's result. Writes `students-<system>.{json,md}`: counts per kind.

A skill the truth doesn't list isn't scored, only listed (`unlisted`): the author may have
forgotten it.
"""

import argparse
import json
import sys
import uuid
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.services.build_profile_workflow import (
    GOOD_ENDINGS,
    LIMITS,
    AgentSource,
    run_profile_agents,
)
from app.services.profile_save import (
    EvidenceDraft,
    JudgedLink,
    drafts_of,
    evidence_by_skill,
    rules_judgements,
)
from app.skills.code_check import code_check
from app.skills.code_finder import limit_code_findings
from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy
from eval.baseline import EVAL_DATE
from eval.profiles import DATA_DIR, GitHubPart
from eval.quota import QuotaWatch

STUDENTS_DIR = DATA_DIR / "students"
RESULTS_DIR = Path(__file__).parent / "results"
QUOTA_STOPPED = 2

Kind = Literal["shown", "hidden", "private", "listed", "inflated", "invented", "teammates"]
IN_CODE = ("shown", "hidden")
FALSE_CLAIMS = ("inflated", "invented", "teammates")
BACKED = ("backed_by_code", "code_only")
"""The results that say: the person's code shows this skill."""


class Truth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Kind
    note: str


class Student(BaseModel):
    """`about` and `truth` are never input to a system."""

    model_config = ConfigDict(extra="forbid")

    id: str
    language: Literal["en", "fr"]
    about: str
    truth: dict[str, Truth]
    cv_text: str
    github: GitHubPart


def load_students(folder: Path = STUDENTS_DIR) -> list[Student]:
    files = sorted(folder.glob("s*.json"))
    return [Student.model_validate_json(f.read_text(encoding="utf-8")) for f in files]


def read_student(
    student: Student, index: SkillIndex
) -> tuple[list[AgentSource], dict[uuid.UUID, list[Finding]]]:
    """The CV and each repo with what the finders give, limited as in the app. A simulated
    repo has no other files than those given, so no language is left unread."""
    cv = AgentSource(id=uuid.uuid4(), kind="cv", text=student.cv_text, language=student.language)
    repos = {
        uuid.uuid4(): find_in_repo(
            repo.model_copy(update={"unread_languages": []}),
            index,
            github_username=student.github.username,
            today=EVAL_DATE,
        )
        for repo in student.github.repos
    }
    sources = [cv, *(AgentSource(id=i, kind="github_repo", text="", language=None) for i in repos)]
    found = find_in_cv(student.cv_text, index, cv_language=student.language)
    return sources, {cv.id: found, **limit_code_findings(repos)}


def score(
    student: Student,
    drafts: Sequence[EvidenceDraft],
    judged: dict[str, list[JudgedLink]],
    categories: dict[str, str | None],
) -> dict[str, Any]:
    """Each skill's comparison result and status, beside the truth."""
    by_id = {d.draft_id: d for d in drafts}
    results: dict[str, dict[str, str]] = {}
    for skill_id, answers in sorted(judged.items()):
        links = [_link(by_id[j.evidence_id], j) for j in answers if j.evidence_id in by_id]
        if links:
            check = code_check(links, categories.get(skill_id), repos_read=True) or "no_comparison"
            results[skill_id] = {"check": check, "status": compute(links).status}
    missing = {"check": "not_found", "status": "not_found"}
    return {
        "id": student.id,
        "language": student.language,
        "skills": {
            skill_id: {"kind": truth.kind, **results.get(skill_id, missing)}
            for skill_id, truth in student.truth.items()
        },
        "unlisted": sorted(
            s for s, r in results.items() if s not in student.truth and r["check"] in BACKED
        ),
    }


def totals(cases: Sequence[dict[str, Any]]) -> dict[str, Any]:
    skills = [skill for case in cases for skill in case["skills"].values()]
    by_kind = {}
    for kind in get_args(Kind):
        of_kind = [s for s in skills if s["kind"] == kind]
        by_kind[kind] = {
            "skills": len(of_kind),
            "checks": dict(Counter(s["check"] for s in of_kind)),
            "demonstrated": sum(s["status"] == "demonstrated" for s in of_kind),
        }
    real = [s for s in skills if s["kind"] in IN_CODE]
    false = [s for s in skills if s["kind"] in FALSE_CLAIMS]
    return {
        "in_code": len(real),
        "in_code_recognised": sum(s["check"] in BACKED for s in real),
        "false_claims": len(false),
        "false_claims_backed": sum(s["check"] in BACKED for s in false),
        "false_claims_demonstrated": sum(s["status"] == "demonstrated" for s in false),
        "by_kind": by_kind,
    }


def markdown(report: dict[str, Any]) -> str:
    t = report["totals"]
    lines = [
        f"# Simulated students (M18.9): {report['system']}",
        "",
        f"{len(report['cases'])} made-up students whose real skills were fixed before their CV "
        "was written: see `eval/data/students/README.md`. They are not real people.",
        "",
        f"- Skills really in their code, recognised: {t['in_code_recognised']} of {t['in_code']}",
        f"- False claims called backed by code: {t['false_claims_backed']} of {t['false_claims']}",
        "- False claims whose status is still *demonstrated*: "
        f"{t['false_claims_demonstrated']} of {t['false_claims']}",
        "",
        "| Truth | Skills | Comparison results | Demonstrated |",
        "|---|---|---|---|",
    ]
    for kind, row in t["by_kind"].items():
        checks = ", ".join(f"{name} {n}" for name, n in sorted(row["checks"].items()))
        lines.append(f"| {kind} | {row['skills']} | {checks} | {row['demonstrated']} |")
    return "\n".join(lines) + "\n"


def _link(draft: EvidenceDraft, judged: JudgedLink) -> Link:
    return Link(
        evidence_id=draft.draft_id,
        source_id=str(draft.source_id),
        type=draft.finding.type,
        judgement=judged.judgement,
        reason_code=judged.reason_code,
        location=draft.finding.location,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=["rules", "agents"], required=True)
    parser.add_argument("--only", choices=["gemini", "ollama"], default="gemini")
    parser.add_argument("--pace", type=float, default=0.0, help="seconds between two calls")
    parser.add_argument("--data", type=Path, default=STUDENTS_DIR)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    index = SkillIndex.from_csv()
    taxonomy = read_taxonomy()
    categories = {row.id: row.category or None for row in taxonomy.skills}
    watch: QuotaWatch | None = None
    if args.system == "agents":
        from eval.run import make_provider

        watch = QuotaWatch(make_provider(args.only), min_interval=args.pace)

    cases = []
    calls = 0
    for student in load_students(args.data):
        sources, findings = read_student(student, index)
        if watch is None:
            drafts = drafts_of(findings)
            judged = {s: rules_judgements(i) for s, i in evidence_by_skill(drafts).items()}
        else:
            budget = RunBudget(LIMITS, clock=watch.clock)
            run = run_profile_agents(
                sources,
                findings,
                catalogue_from_taxonomy(taxonomy),
                llm=budget.client(watch),
                budget=budget,
                language=student.language,
                run_id=uuid.uuid4(),
            )
            if watch.rate_limited or run.outcome.status not in GOOD_ENDINGS:
                print(f"{student.id}: {run.outcome.status}, nothing was written", file=sys.stderr)
                return QUOTA_STOPPED
            drafts, judged = run.drafts, run.links
            calls = sum(watch.answered_by.values())
            print(f"{student.id}: {run.outcome.status}", flush=True)
        cases.append(score(student, drafts, judged, categories))

    report = {"system": args.system, "llm_calls": calls, "totals": totals(cases), "cases": cases}
    args.out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    (args.out / f"students-{args.system}.json").write_text(text, encoding="utf-8")
    (args.out / f"students-{args.system}.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
