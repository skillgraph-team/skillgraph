"""Turns one evaluation report (eval/run.py) into the markdown tables of
`eval/results/<system>.md` (M4.7, M9.1): skills found, matching, operations, coordination
overhead, then every profile. Quality tables have one row per CV language, plus a row
saying why Arabic has nothing to score (D-030: CVs and postings are English or French).
"""

from typing import Any

LANGUAGES = {"en": "English CVs", "fr": "French CVs"}
NO_ARABIC = "Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only)"
SYSTEM_NAMES = {
    "baseline": "System A (rules)",
    "single": "System B (one agent)",
    "multi": "System C (multi-agent)",
    "agents": "System C's profile job only (Profile and Evidence Agents)",
}


def markdown(report: dict[str, Any], name: str) -> str:
    lines = [
        f"# Results: {SYSTEM_NAMES[report['system']]}",
        "",
        f"Written by `python -m eval.run --system {report['system']}` over "
        f"{report['profiles_scored']} profiles (`{name}`). Models: {report['models']}. "
        "How scores are computed: `eval/scoring.py`, `eval/jobs.py`.",
    ]
    if report.get("answered_by"):
        calls = ", ".join(f"{m} {n}" for m, n in report["answered_by"]["total"].items())
        lines += ["", f"Answered by: {calls or 'no LLM call'} (LLM calls per `provider:model`)."]
    lines += _extraction(report)
    lines += _matching(report)
    lines += _operations(report["operations"])
    lines += _per_profile(report)
    return "\n".join(lines) + "\n"


def _pct(value: float | None) -> str:
    return "–" if value is None else f"{100 * value:.0f} %"


def _num(value: float | None) -> str:
    return "–" if value is None else f"{value:g}"


def _skill_row(name: str, s: dict[str, Any]) -> str:
    return (
        f"| {name} | {s['tp'] + s['fn']} | {_pct(s['precision'])} | {_pct(s['recall'])} | "
        f"{_pct(s['f1'])} | {_pct(s['status_accuracy'])} | {_pct(s['confidence_accuracy'])} |"
    )


SKILL_HEAD = (
    "| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |\n"
    "|---|---|---|---|---|---|---|"
)


def _extraction(report: dict[str, Any]) -> list[str]:
    lines = ["", "## Skills found (the profile job)", ""]
    e = report["extraction"]
    if e is None:
        return lines + [
            "Not run: System B has no profile step of its own (D-037, D-038). In the app it "
            "uses the profile System C's agents build, so its numbers here are System C's."
        ]
    lines += [SKILL_HEAD, _skill_row("**All**", e["total"])]
    lines += [_skill_row(LANGUAGES.get(k, k), s) for k, s in e["by_language"].items()]
    lines.append(f"| {NO_ARABIC} | | | | | |")
    return lines


MATCH_HEAD = (
    "| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |\n"
    "|---|---|---|---|---|---|"
)


def _match_row(name: str, m: dict[str, Any]) -> str:
    return (
        f"| {name} | {m['profiles']} | {_pct(m['precision_at_1'])} | "
        f"{_pct(m['precision_at_2'])} | {m['strong']} | {_pct(m['strong_precision'])} |"
    )


def _matching(report: dict[str, Any]) -> list[str]:
    lines = ["", '## Matching (the "Find internships" job)', ""]
    m = report["matching"]
    if m is None:
        reason = (
            "the real profiles have no relevance labels"
            if report["private"]
            else "`agents` is System C's profile job only; `multi` runs the matching too"
        )
        return lines + [f"Not run: {reason}."]
    lines += [
        "Each profile's labeled postings (3 or 4), ranked from the same rules profile for "
        "every system (D-038). Precision@k: of the top k, the share labeled relevant. "
        "Strong precision: of the ranked postings called `strong`, the share relevant.",
        "",
        MATCH_HEAD,
        _match_row("**All**", m["total"]),
        *(_match_row(LANGUAGES.get(k, k), s) for k, s in m["by_language"].items()),
        f"| {NO_ARABIC} | | | | |",
    ]
    return lines


def _operations(ops: dict[str, Any]) -> list[str]:
    c = ops["coordination"]
    lines = [
        "",
        "## Completion, failures, time and cost",
        "",
        "| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out "
        "| Money |",
        "|---|---|---|---|---|---|",
        f"| {_pct(ops['completion_rate'])} ({ops['jobs_completed']}/{ops['jobs_run']} jobs) | "
        f"{_pct(ops['failure_rate'])} ({ops['failed_steps']}/{ops['agent_steps']} steps) | "
        f"{ops['seconds_total']} s ({ops['seconds_per_profile']} s a profile) | "
        f"{ops['llm_calls']} | {ops['tokens_in']} / {ops['tokens_out']} | ${ops['usd']:.2f} |",
        "",
        "| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |",
        "|---|---|---|---|---|---|",
    ]
    for job, t in ops["by_job"].items():
        lines.append(
            f"| {job} | {t['runs']} | {t['completed']} | {_num(t['seconds_per_run'])} | "
            f"{_num(t['llm_calls_per_run'])} | {_num(t['tokens_per_run'])} |"
        )
    lines += [
        "",
        f"Jobs that failed or stopped: {', '.join(ops['not_completed']) or 'none'}.",
        "",
        "## Coordination overhead (matching job, per matched posting)",
        "",
        "| Postings matched | Agent steps | LLM calls | Tokens | Seconds |",
        "|---|---|---|---|---|",
        f"| {c['postings_matched']} | {_num(c['agent_steps_per_posting'])} | "
        f"{_num(c['llm_calls_per_posting'])} | {_num(c['tokens_per_posting'])} | "
        f"{_num(c['seconds_per_posting'])} |",
        "",
        "System B makes one agent step per posting by design (D-037), so System C's "
        "overhead is its row minus System B's.",
    ]
    return lines


def _per_profile(report: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    e, m = report["extraction"], report["matching"]
    if e and "profiles" in e:
        lines += ["", "## Skills found, per profile", "", SKILL_HEAD]
        lines += [_skill_row(p["profile_id"], p) for p in e["profiles"]]
        lines += ["", "### What it got wrong", ""]
        for p in e["profiles"]:
            parts = [
                f"{key.replace('_', ' ')}: {', '.join(p[key])}"
                for key in ("missed", "wrong", "wrong_status")
                if p[key]
            ]
            lines.append(f"- **{p['profile_id']}**: " + ("; ".join(parts) or "nothing"))
    if m:
        lines += [
            "",
            "## Matching, per profile",
            "",
            "| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |",
            "|---|---|---|",
        ]
        for p in m["profiles"]:
            ranked = ", ".join(
                f"{pid} {'✓' if ok else '✗'} {cat}"
                for pid, ok, cat in zip(p["ranked"], p["relevant"], p["categories"], strict=True)
            )
            lines.append(f"| {p['profile_id']} | {p['language']} | {ranked or '– (no result)'} |")
    return lines
