"""Turns every full evaluation run into the final table (M9.2).

    cd backend && uv run python -m eval.summary

Reads `eval/results/runs/<system>-<N>.json` (written by `python -m eval.run --system
<system> --run N`), leaving out quick subsets (`-subset`), real profiles (`-private`) and
runs with injected failures (`-faults`, M9.3), and writes `eval/results/final.md` and
`final.json`: for each system and each number, the **mean over its runs and the spread**
(standard deviation and lowest–highest), for skills found, matching, operations and
coordination overhead. The quality numbers are also given per CV language.

Spread: the sample standard deviation (`statistics.stdev`, 0 with one run). A number a
run couldn't give (strong precision with nothing called strong, failure rate without
agent steps) is left out of that number's mean; `n` says how many runs it has.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

from eval.run import RESULTS_DIR

SYSTEMS = {
    "baseline": "System A (rules)",
    "single": "System B (one agent)",
    "multi": "System C (multi-agent)",
}
LANGUAGES = {"en": "English CVs", "fr": "French CVs"}
EXTRACTION = {
    "precision": "Precision",
    "recall": "Recall",
    "f1": "F1",
    "status_accuracy": "Status accuracy",
    "confidence_accuracy": "Confidence accuracy",
}
MATCHING = {
    "precision_at_1": "Precision@1",
    "precision_at_2": "Precision@2",
    "strong_precision": "Strong precision",
}
OPERATIONS = {
    "completion_rate": "Completion rate",
    "failure_rate": "Failure rate",
    "seconds_per_profile": "Seconds a profile",
    "llm_calls_per_profile": "LLM calls a profile",
    "tokens_per_profile": "Tokens a profile",
}
COORDINATION = {
    "agent_steps_per_posting": "Agent steps",
    "llm_calls_per_posting": "LLM calls",
    "tokens_per_posting": "Tokens",
    "seconds_per_posting": "Seconds",
}
RATES = {*EXTRACTION, *MATCHING, "completion_rate", "failure_rate"}


def spread(values: list[float | None]) -> dict[str, float] | None:
    """Mean, standard deviation, lowest and highest of the values given (None left out)."""
    given = [v for v in values if v is not None]
    if not given:
        return None
    return {
        "mean": statistics.fmean(given),
        "sd": statistics.stdev(given) if len(given) > 1 else 0.0,
        "min": min(given),
        "max": max(given),
        "n": len(given),
    }


def load_runs(runs_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Each system's full runs, in run order."""
    out: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(runs_dir.glob("*.json")):
        if any(part in path.stem for part in ("-subset", "-private", "-faults")):
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        out.setdefault(report["system"], []).append(report)
    for reports in out.values():
        reports.sort(key=lambda r: r["run"])
    return out


def summarize(reports: list[dict[str, Any]]) -> dict[str, Any]:
    def part(key: str, metrics: dict[str, str]) -> dict[str, Any] | None:
        given = [r[key] for r in reports if r[key] is not None]
        if not given:
            return None
        langs = sorted({lang for g in given for lang in g["by_language"]})
        return {
            "total": {m: spread([g["total"][m] for g in given]) for m in metrics},
            "by_language": {
                lang: {
                    m: spread([g["by_language"].get(lang, {}).get(m) for g in given])
                    for m in metrics
                }
                for lang in langs
            },
        }

    def ops(r: dict[str, Any]) -> dict[str, Any]:
        o, n = r["operations"], r["profiles_scored"]
        return {
            "completion_rate": o["completion_rate"],
            "failure_rate": o["failure_rate"],
            "seconds_per_profile": o["seconds_per_profile"],
            "llm_calls_per_profile": o["llm_calls"] / n,
            "tokens_per_profile": (o["tokens_in"] + o["tokens_out"]) / n,
        }

    return {
        "runs": [r["run"] for r in reports],
        "dates": sorted({r["date"] for r in reports}),
        "models": sorted({r["models"] for r in reports}),
        "not_completed": [
            f"run {r['run']}: {job}" for r in reports for job in r["operations"]["not_completed"]
        ],
        "extraction": part("extraction", EXTRACTION),
        "matching": part("matching", MATCHING),
        "operations": {m: spread([ops(r)[m] for r in reports]) for m in OPERATIONS},
        "coordination": {
            m: spread([r["operations"]["coordination"][m] for r in reports]) for m in COORDINATION
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.summary", description=__doc__)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    runs = load_runs(args.out / "runs")
    if not any(s in runs for s in SYSTEMS):
        print(f"There are no runs in {args.out / 'runs'}.", file=sys.stderr)
        return 1
    data: dict[str, Any] = {"systems": {s: summarize(runs[s]) for s in SYSTEMS if s in runs}}
    single, multi = data["systems"].get("single"), data["systems"].get("multi")
    if single and multi:
        data["overhead_multi_minus_single"] = {
            m: _diff(multi["coordination"][m], single["coordination"][m]) for m in COORDINATION
        }
    (args.out / "final.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "final.md").write_text(markdown(data), encoding="utf-8")
    print(f"final: {', '.join(f'{s} {len(v["runs"])} runs' for s, v in data['systems'].items())}")
    return 0


def _diff(a: dict[str, float] | None, b: dict[str, float] | None) -> float | None:
    return a["mean"] - b["mean"] if a and b else None


# --- the markdown ----------------------------------------------------------------------------


def _cell(metric: str, s: dict[str, float] | None) -> str:
    if s is None:
        return "–"
    if metric in RATES:
        mean, sd, low, high = (100 * s[k] for k in ("mean", "sd", "min", "max"))
        return f"{mean:.0f} % ± {sd:.0f} ({low:.0f}–{high:.0f})"
    return f"{s['mean']:,.0f} ± {s['sd']:,.0f} ({s['min']:,.0f}–{s['max']:,.0f})"


def _table(
    data: dict[str, Any], metrics: dict[str, str], row: Any, first: str = "System"
) -> list[str]:
    lines = [
        f"| {first} | " + " | ".join(metrics.values()) + " |",
        "|---" * (len(metrics) + 1) + "|",
    ]
    for system, name in SYSTEMS.items():
        summary = data["systems"].get(system)
        values = row(summary) if summary else None
        if values is None:
            reason = "not run yet" if summary is None else "not applicable (see below)"
            lines.append(f"| {name} | {reason} |" + " |" * (len(metrics) - 1))
        else:
            lines.append(
                f"| {name} | " + " | ".join(_cell(m, values.get(m)) for m in metrics) + " |"
            )
    return lines


def markdown(data: dict[str, Any]) -> str:
    systems = data["systems"]
    lines = [
        "# Final results: rules, one agent, several agents",
        "",
        "Written by `python -m eval.summary` from every full run in `eval/results/runs/` "
        "(`python -m eval.run --system <system> --run N`). Each cell: **mean ± standard "
        "deviation (lowest–highest)** over the runs. How each number is computed: "
        "`eval/scoring.py`, `eval/jobs.py`; what the systems get: D-038.",
        "",
        "| System | Runs | Dates | Models |",
        "|---|---|---|---|",
    ]
    for system, name in SYSTEMS.items():
        s = systems.get(system)
        lines.append(
            f"| {name} | {len(s['runs'])} | {', '.join(s['dates'])} | {', '.join(s['models'])} |"
            if s
            else f"| {name} | 0 | – | – |"
        )

    def part(key: str) -> Any:
        return lambda s: s[key]["total"] if s[key] else None

    def lang(key: str, code: str) -> Any:
        return lambda s: s[key]["by_language"].get(code) if s[key] else None

    no_arabic = "Arabic CVs: none to score (D-030, Arabic is interface-only)."
    lines += ["", "## Skills found (the profile job)", ""]
    lines += _table(data, EXTRACTION, part("extraction"))
    for code, title in LANGUAGES.items():
        lines += ["", f"**{title}**", ""] + _table(data, EXTRACTION, lang("extraction", code))
    lines += [
        "",
        no_arabic + " System B has no profile job of its own: in the app it uses System "
        "C's profile (D-037, D-038).",
        "",
        '## Matching (the "Find internships" job)',
        "",
        "Each profile's 3 or 4 labeled postings, ranked from the same rules profile by "
        "every system (D-038).",
        "",
    ]
    lines += _table(data, MATCHING, part("matching"))
    for code, title in LANGUAGES.items():
        lines += ["", f"**{title}**", ""] + _table(data, MATCHING, lang("matching", code))
    lines += ["", no_arabic, "", "## Completion, failures, time and cost", ""]
    lines += _table(data, OPERATIONS, lambda s: s["operations"])
    lines += [
        "",
        "Completion rate: jobs that ended with a result. Failure rate: agent steps that "
        "failed after their retries (the rules then fill in). Money: $0 for every run "
        "(free models, D-034).",
        "",
        "Jobs that failed or stopped: "
        + (
            "; ".join(
                f"{SYSTEMS[s]}: {', '.join(v['not_completed'])}"
                for s, v in systems.items()
                if v["not_completed"]
            )
            or "none"
        )
        + ".",
        "",
        "## Coordination overhead (matching job, per matched posting)",
        "",
    ]
    lines += _table(data, COORDINATION, lambda s: s["coordination"])
    overhead = data.get("overhead_multi_minus_single")
    if overhead:
        cells = " | ".join(
            "–" if overhead[m] is None else f"{overhead[m]:+,.1f}" for m in COORDINATION
        )
        lines.append(f"| **C minus B** (means) | {cells} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
