"""Runs one version of SkillGraph on every test profile and scores it (M4.7).

    cd backend && uv run python -m eval.run --system baseline

Writes `eval/results/<system>.json` (every number, per profile and in total) and
`eval/results/<system>.md` (the same as tables). Scores: precision, recall and F1 for
the skills found, and accuracy for status and confidence (eval/scoring.py), in total
and per CV language.

- `--system`: `baseline` (System A, the rules). `single` and `multi` come with M8.5 and
  M9.1 and are refused until then.
- `--private`: score the real profiles in eval/data/private/ instead (D-013). Written
  as `<system>-private.*`, with totals only (no per-profile details), so the files hold
  scores and nothing from a real person and can be committed.
- `--out`: another folder for the results (tests use it).
"""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.skills.index import SkillIndex
from eval.baseline import run_baseline
from eval.labels import LABELS_DIR, PRIVATE_LABELS_DIR, load_labels
from eval.profiles import PRIVATE_PROFILES_DIR, PROFILES_DIR, TestProfile, load_profiles
from eval.scoring import ProfileScore, Score, SystemSkill, score_profile, total

RESULTS_DIR = Path(__file__).parent / "results"
SYSTEMS: dict[str, Callable[[TestProfile, SkillIndex], list[SystemSkill]] | None] = {
    "baseline": run_baseline,
    "single": None,  # M8.5
    "multi": None,  # M9.1
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__)
    parser.add_argument("--system", choices=sorted(SYSTEMS), required=True)
    parser.add_argument("--private", action="store_true", help="score the real profiles")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    system = SYSTEMS[args.system]
    if system is None:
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

    index = SkillIndex.from_csv()
    scores = [score_profile(labels[p.id], system(p, index)) for p in profiles]
    report = _report(args.system, profiles, scores, private=args.private)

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
