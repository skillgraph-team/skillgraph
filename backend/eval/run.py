"""Runs one version of SkillGraph on every test profile and scores it (M4.7).

    cd backend && uv run python -m eval.run --system baseline

Writes `eval/results/<system>.json` (every number, per profile and in total) and
`eval/results/<system>.md` (the same as tables). Scores: precision, recall and F1 for
the skills found, and accuracy for status and confidence (eval/scoring.py), in total
and per CV language.

- `--system`: `baseline` (System A, the rules), or `agents` (System C's profile half,
  the Profile and Evidence Agents, eval/agents.py, M6.6). `agents` needs a live model
  (`LLM_MODE=live` or `record`); `--only ollama|gemini` picks one provider. `single` and
  `multi` (the whole System C, with matching) come with M8.5 and M9.1 and are refused
  until then.
- `--private`: score the real profiles in eval/data/private/ instead (D-013). Written
  as `<system>-private.*`, with totals only (no per-profile details), so the files hold
  scores and nothing from a real person and can be committed.
- `--out`: another folder for the results (tests use it).

Every report also has `cost`: the seconds each profile took, and for `agents` the LLM
calls and tokens, the model, and the runs that failed or stopped (their profile then
scores as all missed). Money is $0: both models used are free (D-034).
"""

import argparse
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.skills.index import SkillIndex
from eval.baseline import run_baseline
from eval.labels import LABELS_DIR, PRIVATE_LABELS_DIR, load_labels
from eval.profiles import PRIVATE_PROFILES_DIR, PROFILES_DIR, TestProfile, load_profiles
from eval.scoring import ProfileScore, Score, SystemSkill, score_profile, total

RESULTS_DIR = Path(__file__).parent / "results"
System = Callable[[TestProfile, SkillIndex], list[SystemSkill]]
SYSTEMS: dict[str, Callable[[str | None], System] | None] = {
    "baseline": lambda only: run_baseline,
    "agents": lambda only: _agent_system(only),
    "single": None,  # M8.5
    "multi": None,  # M9.1
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__)
    parser.add_argument("--system", choices=sorted(SYSTEMS), required=True)
    parser.add_argument("--private", action="store_true", help="score the real profiles")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    parser.add_argument("--only", choices=["gemini", "ollama"], help="agents: one provider")
    args = parser.parse_args(argv)

    make_system = SYSTEMS[args.system]
    if make_system is None:
        print(f"System {args.system!r} is not available yet.", file=sys.stderr)
        return 2
    profiles = load_profiles(PRIVATE_PROFILES_DIR if args.private else PROFILES_DIR)
    labels = {
        lab.profile_id: lab
        for lab in load_labels(PRIVATE_LABELS_DIR if args.private else LABELS_DIR)
    }
    unlabeled = [p.id for p in profiles if p.id not in labels]
    if not profiles or unlabeled:
        print(f"No profiles, or profiles without labels: {unlabeled}", file=sys.stderr)
        return 1

    system = make_system(args.only)
    index = SkillIndex.from_csv()
    scores = []
    seconds: dict[str, float] = {}
    for profile in profiles:
        started = time.monotonic()
        scores.append(score_profile(labels[profile.id], system(profile, index)))
        seconds[profile.id] = round(time.monotonic() - started, 3)
    report = _report(args.system, profiles, scores, private=args.private)
    report["cost"] = _cost(system, seconds, private=args.private, only=args.only)

    args.out.mkdir(parents=True, exist_ok=True)
    name = f"{args.system}-private" if args.private else args.system
    (args.out / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / f"{name}.md").write_text(_markdown(report), encoding="utf-8")
    t = report["total"]
    print(
        f"{name}: precision {t['precision']:.2f}, recall {t['recall']:.2f}, F1 {t['f1']:.2f}"
        f" -> {args.out / name}.md"
    )
    return 0


def _report(
    system: str, profiles: list[TestProfile], scores: list[ProfileScore], *, private: bool
) -> dict[str, Any]:
    language = {p.id: p.language for p in profiles}
    by_language: dict[str, Score] = {
        lang: total([s for s in scores if language[s.profile_id] == lang])
        for lang in sorted(set(language.values()))
    }
    report: dict[str, Any] = {
        "system": system,
        "profiles_scored": len(scores),
        "total": total(scores).summary(),
        "by_language": {lang: score.summary() for lang, score in by_language.items()},
    }
    if not private:
        report["profiles"] = [
            {
                "profile_id": s.profile_id,
                "language": language[s.profile_id],
                **s.summary(),
                "missed": s.missed,
                "wrong": s.wrong,
                "wrong_status": s.wrong_status,
                "ignored": s.ignored,
            }
            for s in scores
        ]
    return report


def _agent_system(only: str | None) -> System:
    from app.config import get_settings
    from app.llm.factory import build_provider
    from eval.agents import AgentSystem

    return AgentSystem(build_provider(get_settings(), only=only))


def _cost(
    system: System, seconds: dict[str, float], *, private: bool, only: str | None
) -> dict[str, Any]:
    cost: dict[str, Any] = {
        "usd": 0.0,
        "seconds_total": round(sum(seconds.values()), 2),
        "seconds_per_profile": round(sum(seconds.values()) / max(len(seconds), 1), 2),
    }
    runs = getattr(system, "runs", None)
    if runs is not None:
        from app.config import get_settings

        s = get_settings()
        cost |= {
            "models": {"gemini": s.gemini_model, "ollama": s.ollama_model}[only]
            if only
            else f"{s.llm_providers} ({s.gemini_model}, {s.ollama_model})",
            "llm_calls": sum(r.llm_calls for r in runs),
            "tokens_in": sum(r.tokens_in for r in runs),
            "tokens_out": sum(r.tokens_out for r in runs),
            "runs_not_ok": [r.profile_id for r in runs if r.status not in ("succeeded", "partial")],
        }
        if not private:
            cost["per_profile"] = [vars(r) for r in runs]
    elif not private:
        cost["per_profile"] = [{"profile_id": k, "seconds": v} for k, v in seconds.items()]
    return cost


def _pct(value: float | None) -> str:
    return "–" if value is None else f"{100 * value:.0f} %"


def _row(name: str, s: dict[str, Any]) -> str:
    return (
        f"| {name} | {s['tp'] + s['fn']} | {_pct(s['precision'])} | {_pct(s['recall'])} | "
        f"{_pct(s['f1'])} | {_pct(s['status_accuracy'])} | {_pct(s['confidence_accuracy'])} |"
    )


def _markdown(report: dict[str, Any]) -> str:
    head = (
        "| | Labeled skills | Precision | Recall | F1 | Status accuracy "
        "| Confidence accuracy |\n|---|---|---|---|---|---|---|"
    )
    lines = [
        f"# Results: {report['system']}",
        "",
        f"Written by `python -m eval.run --system {report['system']}` over "
        f"{report['profiles_scored']} profiles. How scores are computed: `eval/scoring.py`.",
        "",
        head,
        _row("**All**", report["total"]),
        *(_row(f"CVs in {lang}", s) for lang, s in report["by_language"].items()),
    ]
    cost = report.get("cost", {})
    if cost:
        lines += [
            "",
            "## Cost and time",
            "",
            f"- Money: ${cost['usd']:.2f}. Time: {cost['seconds_total']} s in total, "
            f"{cost['seconds_per_profile']} s per profile.",
        ]
        if "llm_calls" in cost:
            lines += [
                f"- LLM: {cost['llm_calls']} calls, {cost['tokens_in']} tokens in, "
                f"{cost['tokens_out']} tokens out. Providers: {cost['models']}.",
                f"- Runs that failed or stopped: {', '.join(cost['runs_not_ok']) or 'none'}.",
            ]
    if "profiles" in report:
        lines += ["", "## Per profile", "", head]
        lines += [_row(p["profile_id"], p) for p in report["profiles"]]
        lines += ["", "## What it got wrong", ""]
        for p in report["profiles"]:
            parts = [
                f"{key.replace('_', ' ')}: {', '.join(p[key])}"
                for key in ("missed", "wrong", "wrong_status")
                if p[key]
            ]
            lines.append(f"- **{p['profile_id']}**: " + ("; ".join(parts) or "nothing"))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
