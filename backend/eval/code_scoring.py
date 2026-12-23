"""Scores the check of code reading (M18.6): one student's found skills against the
expectations (`score`), the sums (`totals`), and the report's tables (`markdown`).

A skill is `supports` when at least one of its links supports it, otherwise `weak`. A found
skill without a label is `wrong`, except the broad ones (`BROAD`: areas, practices, AI
fields): the labels only cover them when the evidence model names them (REST API), so the
others are listed as `not_scored`.
"""

from typing import Any, Literal

from pydantic import BaseModel

from app.skills.taxonomy import read_taxonomy
from eval.code_cases import CodeCase

BROAD = frozenset({"area", "practice", "ai"})
"""Skill categories (skills.csv) that are not scored without a label."""


class FoundSkill(BaseModel):
    judgement: Literal["supports", "weak"]
    basis: list[str]
    """The links' types and reason codes: `repo_code code_uses_skill`, each once."""


def score(case: CodeCase, skills: dict[str, FoundSkill]) -> dict[str, Any]:
    category = {s.id: s.category for s in read_taxonomy().skills}
    must_find = {s for s, e in case.expected.items() if e.judgement != "at_most_weak"}
    unlabelled = {
        s: f.judgement
        for s, f in skills.items()
        if s not in case.expected and s not in case.forbidden
    }
    judged = {s: e for s, e in case.expected.items() if s in skills}
    return {
        "id": case.id,
        "language": case.language,
        "found": sorted(must_find & skills.keys()),
        "missed": sorted(must_find - skills.keys()),
        "judged": len(judged),
        "misjudged": {
            s: {"expected": e.judgement, "got": skills[s].judgement}
            for s, e in sorted(judged.items())
            if (e.judgement == "supports") != (skills[s].judgement == "supports")
        },
        "should_support": sorted(s for s, e in case.expected.items() if e.judgement == "supports"),
        "wrong": {s: j for s, j in sorted(unlabelled.items()) if category[s] not in BROAD},
        "forbidden_found": {s: skills[s].judgement for s in sorted(case.forbidden) if s in skills},
        "not_scored": {s: j for s, j in sorted(unlabelled.items()) if category[s] in BROAD},
        "skills": {s: f.model_dump() for s, f in sorted(skills.items())},
    }


def totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    found = sum(len(r["found"]) for r in rows)
    expected = found + sum(len(r["missed"]) for r in rows)
    judged = sum(r["judged"] for r in rows)
    misjudged = [m for r in rows for m in r["misjudged"].values()]
    unexpected = [j for r in rows for j in (*r["wrong"].values(), *r["forbidden_found"].values())]
    return {
        "expected": expected,
        "recall": _share(found, expected),
        "should_support": sum(len(r["should_support"]) for r in rows),
        "supported": sum(
            r["skills"].get(s, {}).get("judgement") == "supports"
            for r in rows
            for s in r["should_support"]
        ),
        "judgement_accuracy": _share(judged - len(misjudged), judged),
        "supported_wrongly": [m["got"] for m in misjudged].count("supports")
        + unexpected.count("supports"),
        "wrong": sum(len(r["wrong"]) for r in rows),
        "forbidden_found": sum(len(r["forbidden_found"]) for r in rows),
    }


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


LINES = (
    ("recall", "Expected skills found (recall)"),
    ("supported", "Demonstrated skills recognised as demonstrated"),
    ("judgement_accuracy", "Judged right (`supports` or `weak`), of the labelled skills found"),
    ("supported_wrongly", "Called demonstrated when they shouldn't be"),
    ("wrong", "Skills found that no label expects"),
    ("forbidden_found", "Forbidden skills found"),
)


def markdown(report: dict[str, Any]) -> str:
    before, after = report["before"], report["after"]
    lines = [
        f"# Reading code (M18.6): {report['system']}",
        "",
        f"{len(report['cases'])} made-up students, {after['expected']} expected skills, "
        f"{after['should_support']} of them demonstrated by the repos. "
        + (
            "Labelled by an AI author who hadn't seen the finder, before any run: see "
            "`eval/data/code_repos_heldout/README.md`."
            if report.get("held_out")
            else "Written by the same author as the rules: see `eval/data/code_repos/README.md`."
        ),
        "",
    ]
    if report["system"] == "agents":
        lines += [
            f"{report['llm_calls']} LLM calls, {report['seconds']} s without the pacing, "
            f'answered by {report["answered_by"]}. "Without code" is judged by the rules: '
            "without code only facts are left (shares, packages, README), and the agents "
            "can't judge those otherwise.",
            "",
        ]
    if report.get("run_again"):
        lines += [
            f"Run again because the model's provider was down: {', '.join(report['run_again'])}.",
            "",
        ]
    lines += ["| | Without code | With code |", "|---|---|---|"]
    for key, label in LINES:
        old, new = before[key], after[key]
        if key == "supported":
            old, new = (f"{n} of {after['should_support']}" for n in (old, new))
        lines.append(f"| {label} | {old} | {new} |")
    lines += [
        "",
        "## With code, per student",
        "",
        "| Student | Found | Missed | Misjudged | Wrong | Forbidden |",
        "|---|---|---|---|---|---|",
    ]
    for r in report["cases"]:
        misjudged = ", ".join(
            f"{s} ({m['got']}, expected {m['expected']})" for s, m in r["misjudged"].items()
        )
        total = len(r["found"]) + len(r["missed"])
        lines.append(
            f"| {r['id']} ({r['language']}) | {len(r['found'])} of {total} "
            f"| {', '.join(r['missed'])} | {misjudged} | {_named(r['wrong'])} "
            f"| {_named(r['forbidden_found'])} |"
        )
    broad = sorted({f"{s} ({j})" for r in report["cases"] for s, j in r["not_scored"].items()})
    lines += ["", f"Broad skills found without a label, not scored: {', '.join(broad) or 'none'}."]
    return "\n".join(lines) + "\n"


def _named(skills: dict[str, str]) -> str:
    return ", ".join(f"{s} ({j})" for s, j in skills.items())
