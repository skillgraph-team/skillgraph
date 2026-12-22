"""Is the Profile Agent worth its calls? What it adds to the rules, on CV text only.

    cd backend && uv run python -m eval.profile_agent --data messy --runs 3 --pace 5
    cd backend && uv run python -m eval.profile_agent --data main --pace 5

`messy`: 8 made-up CVs with typos, lost headings, broken lines and skills described without
their name (eval/data/messy_cvs/). Each lists the skills it shows (`expected`) and the
debatable ones (`arguable`), which count neither for nor against. Written before the first
run. `main`: the 17 test profiles and their labels (nothing is arguable there).

Only the Profile Agent runs (one call per CV): the Evidence Agent never adds or removes a
skill, so it can't change these numbers. Every skill the agent adds to the rules' is listed
with its quote, so a "wrong" one can be read and judged by a person.
Writes `eval/results/profile-agent-<data>.json` and `.md`.
Needs a live model: `LLM_MODE=live GEMINI_MODEL=gemini-3.5-flash-lite` (`gemini-3.8-flash`
allows only 20 free requests a day).
"""

import argparse
import json
import uuid
from pathlib import Path
from typing import Any

from app.agents.profile import catalogue_from_taxonomy, profile_context, profile_runner
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import Plan, PlanStep, run_plan
from app.skills.cv_finder import find_in_cv
from app.skills.index import SkillIndex
from app.skills.taxonomy import read_taxonomy
from eval.baseline import found_evidence
from eval.labels import load_labels
from eval.profiles import load_profiles
from eval.quota import QuotaWatch
from eval.run import QUOTA_STOPPED, RESULTS_DIR, make_provider

MESSY = Path(__file__).parent / "data" / "messy_cvs"


def cases(data: str, index: SkillIndex) -> list[dict[str, Any]]:
    """Each CV with its right answers and what the rules find."""
    if data == "main":
        labels = {lab.profile_id: [s.skill_id for s in lab.skills] for lab in load_labels()}
        return [
            {
                "id": p.id,
                "language": p.language,
                "cv_text": p.cv_text,
                "expected": labels[p.id],
                "arguable": [],
                "rules": sorted({s for _, f in found_evidence(p, index) for s in f.skill_ids}),
            }
            for p in load_profiles()
        ]
    out = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(MESSY.glob("m*.json"))]
    for c in out:
        found = find_in_cv(c["cv_text"], index, cv_language=c["language"])
        c["rules"] = sorted({s for f in found for s in f.skill_ids})
    return out


def counts(case: dict[str, Any], skills: set[str]) -> dict[str, int]:
    expected, arguable = set(case["expected"]), set(case["arguable"])
    return {
        "right": len(skills & expected),
        "wrong": len(skills - expected - arguable),
        "missed": len(expected - skills),
    }


def summary(rows: list[dict[str, int]]) -> dict[str, Any]:
    right, wrong, missed = (sum(r[k] for r in rows) for k in ("right", "wrong", "missed"))
    return {
        "right": right,
        "wrong": wrong,
        "missed": missed,
        "precision": round(right / (right + wrong), 3) if right + wrong else None,
        "recall": round(right / (right + missed), 3) if right + missed else None,
    }


def verdict(case: dict[str, Any], skill: str) -> str:
    if skill in case["expected"]:
        return "right"
    return "arguable" if skill in case["arguable"] else "wrong"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", choices=["messy", "main"], required=True)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--only", choices=["gemini", "ollama"])
    parser.add_argument("--pace", type=float, default=0.0)
    args = parser.parse_args(argv)
    catalogue = catalogue_from_taxonomy(read_taxonomy())
    todo = cases(args.data, SkillIndex.from_csv())
    provider = QuotaWatch(make_provider(args.only), min_interval=args.pace)
    runs: list[dict[str, Any]] = []
    for number in range(1, args.runs + 1):
        rows, added, failed = [], [], []
        for case in todo:
            budget = RunBudget(clock=provider.clock)
            step = PlanStep(
                id="find",
                agent="profile",
                task="find_skills",
                expected_schema="profile_findings_v1",
                context=profile_context("cv", case["cv_text"], catalogue),
            )
            result = run_plan(
                Plan(steps=(step,)),
                context={},
                language=case["language"],
                runners={"profile": profile_runner(budget.client(provider), catalogue)},
                budget=budget,
                run_id=uuid.uuid4(),
            )
            if provider.rate_limited:
                print(f"stopped: rate limited ({provider.last_limit})")
                return QUOTA_STOPPED
            findings: Any = result.results.get("find", {}).get("findings", [])
            if "find" not in result.results:
                failed.append(case["id"])
            quotes: dict[str, str] = {f["skill_id"]: f["quote"] for f in reversed(findings)}
            rules = set(case["rules"])
            rows.append(counts(case, rules | quotes.keys()))
            added += [
                {"cv": case["id"], "skill": s, "verdict": verdict(case, s), "quote": quotes[s]}
                for s in sorted(quotes.keys() - rules)
            ]
        runs.append({"run": number, "total": summary(rows), "added": added, "failed": failed})
        print(f"run {number}: {runs[-1]['total']} failed: {failed}", flush=True)
    report = {
        "data": args.data,
        "rules": summary([counts(c, set(c["rules"])) for c in todo]),
        "rules_wrong": {
            c["id"]: sorted(set(c["rules"]) - set(c["expected"]) - set(c["arguable"])) for c in todo
        },
        "runs": runs,
        "answered_by": dict(provider.answered_by),
    }
    out = RESULTS_DIR / f"profile-agent-{args.data}"
    out.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    out.with_suffix(".md").write_text(markdown(report), encoding="utf-8")
    return 0


def markdown(report: dict[str, Any]) -> str:
    lines = [f"# What the Profile Agent adds to the rules ({report['data']} CVs)", ""]
    lines += ["| | Right | Wrong | Missed | Precision | Recall |", "|---|---|---|---|---|---|"]
    named = [("Rules alone", report["rules"])]
    named += [(f"With the agent, run {r['run']}", r["total"]) for r in report["runs"]]
    lines += [f"| {name} | " + " | ".join(str(v) for v in t.values()) + " |" for name, t in named]
    lines += ["", f"Answered by: {report['answered_by']}", "", "## Skills the agent added", ""]
    lines += ["| Run | CV | Skill | Verdict | Quote |", "|---|---|---|---|---|"]
    for r in report["runs"]:
        for a in r["added"]:
            quote = " ".join(a["quote"].split()).replace("|", "/")
            lines.append(f"| {r['run']} | {a['cv']} | {a['skill']} | {a['verdict']} | {quote} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
