"""The failure-recovery table (M9.3): how Systems B and C cope when a share of their LLM
calls fail.

    cd backend && LLM_MODE=live uv run python -m eval.run --system multi --only ollama \\
        --run 1 --profiles p01,p03,p05,p12,p14,p16 --inject-failures 0.3 --seed 1
    cd backend && uv run python -m eval.recovery

Reads every run in `eval/results/runs/` made with `--inject-failures` (eval/faults.py),
and the same system's runs without injected failures (the M9.2 runs, rate 0) **on the
same profiles only**, so each row compares like with like. Writes
`eval/results/recovery.md` and `recovery.json`: one row per system and failure rate,
each number the mean over that row's runs:
- calls that failed (the share actually injected, to check the rate);
- completion rate (jobs that ended with a result) and failure rate (agent steps that
  failed after their retries, then filled in by the rules);
- quality: skills F1 (System C only: B has no profile job) and matching precision@1;
- seconds and LLM calls per profile: what recovering costs.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

from eval.jobs import COMPLETED
from eval.run import RESULTS_DIR

SYSTEMS = {"single": "System B (one agent)", "multi": "System C (multi-agent)"}
COLUMNS = {
    "injected_share": "Calls failed",
    "completion_rate": "Completion rate",
    "failure_rate": "Failure rate (agent steps)",
    "f1": "Skills F1",
    "precision_at_1": "Precision@1",
    "seconds_per_profile": "Seconds a profile",
    "llm_calls_per_profile": "LLM calls a profile",
}
RATES = {"injected_share", "completion_rate", "failure_rate", "f1", "precision_at_1"}


def load(runs_dir: Path) -> list[dict[str, Any]]:
    """Every run of B and C with per-profile details (no `-private` runs)."""
    reports = []
    for path in sorted(runs_dir.glob("*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["system"] in SYSTEMS and not report.get("private"):
            reports.append(report)
    return reports


def measure(report: dict[str, Any], profiles: set[str]) -> dict[str, float | None]:
    """One run's numbers, counting only `profiles`."""
    jobs = [j for j in report["operations"]["jobs"] if j["profile_id"] in profiles]
    steps = sum(j["agent_steps"] for j in jobs)
    extraction = [
        p for p in (report["extraction"] or {}).get("profiles", []) if p["profile_id"] in profiles
    ]
    tp, fp, fn = (sum(p[k] for p in extraction) for k in ("tp", "fp", "fn"))
    matching = [
        p for p in (report["matching"] or {}).get("profiles", []) if p["profile_id"] in profiles
    ]
    faults = report.get("faults")
    count = len({j["profile_id"] for j in jobs}) or 1
    return {
        "injected_share": faults["injected"] / faults["calls"]
        if faults and faults["calls"]
        else (None if faults else 0.0),
        "completion_rate": sum(j["status"] in COMPLETED for j in jobs) / len(jobs)
        if jobs
        else None,
        "failure_rate": sum(j["failed_steps"] for j in jobs) / steps if steps else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if extraction and (tp + fp + fn) else None,
        "precision_at_1": sum(p["hits_at_1"] for p in matching) / len(matching)
        if matching
        else None,
        "seconds_per_profile": sum(j["seconds"] for j in jobs) / count,
        "llm_calls_per_profile": sum(j["llm_calls"] for j in jobs) / count,
    }


def rows(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for system in SYSTEMS:
        mine = [r for r in reports if r["system"] == system]
        faulty = [r for r in mine if r.get("faults")]
        if not faulty:
            continue
        profiles = {j["profile_id"] for r in faulty for j in r["operations"]["jobs"]}
        clean = [
            r
            for r in mine
            if not r.get("faults")
            and profiles <= {j["profile_id"] for j in r["operations"]["jobs"]}
        ]
        groups: dict[float, list[dict[str, Any]]] = {0.0: clean} if clean else {}
        for r in faulty:
            groups.setdefault(r["faults"]["rate"], []).append(r)
        for rate, group in sorted(groups.items()):
            measured = [measure(r, profiles) for r in group]
            row: dict[str, Any] = {
                "system": system,
                "rate": rate,
                "runs": len(group),
                "profiles": sorted(profiles),
            }
            for key in COLUMNS:
                given = [v for m in measured if (v := m[key]) is not None]
                row[key] = statistics.fmean(given) if given else None
            out.append(row)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.recovery", description=__doc__)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    table = rows(load(args.out / "runs"))
    if not any(r["rate"] > 0 for r in table):
        print(f"There are no runs with injected failures in {args.out / 'runs'}.", file=sys.stderr)
        return 1
    (args.out / "recovery.json").write_text(
        json.dumps({"rows": table}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "recovery.md").write_text(markdown(table), encoding="utf-8")
    print(f"recovery: {len(table)} rows -> {args.out / 'recovery.md'}")
    return 0


def _cell(key: str, value: float | None) -> str:
    if value is None:
        return "–"
    return f"{100 * value:.0f} %" if key in RATES else f"{value:,.0f}"


def markdown(table: list[dict[str, Any]]) -> str:
    lines = [
        "# Failure recovery: Systems B and C with injected failures",
        "",
        "Written by `python -m eval.recovery`. A share of the LLM calls fail on purpose "
        "(eval/faults.py): half as an unavailable model (the step is retried, 3 attempts), "
        "half as an answer that isn't JSON (one repair, then a retry). Rate 0 is the same "
        "system's M9.2 runs on the same profiles. Each cell is the mean over the row's runs.",
        "",
        "| System | Injected failure rate | Runs | " + " | ".join(COLUMNS.values()) + " |",
        "|---" * (len(COLUMNS) + 3) + "|",
    ]
    for r in table:
        cells = " | ".join(_cell(k, r[k]) for k in COLUMNS)
        lines.append(
            f"| {SYSTEMS[r['system']]} | {100 * r['rate']:.0f} % | {r['runs']} | {cells} |"
        )
    profiles = sorted({p for r in table for p in r["profiles"]})
    lines += [
        "",
        f"Profiles: {', '.join(profiles)}. Completion rate: jobs that ended with a result. "
        "Failure rate: agent steps that still failed after their retries; the rules then "
        "filled in, so a job can complete with failed steps. Skills F1 is System C's "
        "profile job; System B has none (D-038).",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
