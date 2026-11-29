"""Scores a matcher on the labeled profile × posting pairs (M7.3).

    cd backend && uv run python -m eval.match --system baseline

`baseline` is System A end to end: the rules build the profile (eval/baseline.py), the
rules read the posting (app/skills/posting_finder.py), and the rule-based matcher
(app/skills/posting_match.py) gives a category. A pair is **predicted relevant** when the
category is `strong`; the labels (eval/data/opportunities/relevance.json) say whether a
careful recruiter would shortlist the profile.

Writes `eval/results/matching-<system>.json` and `.md`: precision (of the pairs called
strong, how many are relevant: the number M7.3 records), recall, accuracy, the counts,
the same with "strong or partial" counted as relevant, and every pair with its
category, score, label and the label's reason.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.skills.index import SkillIndex
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import MatchResult, ProfileSkill, match_posting, parents_of
from app.skills.taxonomy import read_taxonomy
from eval.baseline import run_baseline
from eval.opportunities import load_postings, load_relevance
from eval.profiles import load_profiles

RESULTS_DIR = Path(__file__).parent / "results"
SYSTEMS = ("baseline",)  # the Matching Agent (M7.5) adds "agents"


def run(system: str) -> dict[str, Any]:
    assert system in SYSTEMS
    index = SkillIndex.from_csv()
    parents = parents_of((r.child_id, r.parent_id) for r in read_taxonomy().relations)
    profiles = {p.id: p for p in load_profiles()}
    postings = {p.id: p for p in load_postings()}
    skills: dict[str, list[ProfileSkill]] = {}
    pairs = []
    for label in load_relevance():
        if label.profile_id not in skills:
            skills[label.profile_id] = [
                ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
                for s in run_baseline(profiles[label.profile_id], index)
            ]
        requirements = find_requirements(postings[label.posting_id].description, index)
        result = match_posting(skills[label.profile_id], requirements, parents=parents)
        pairs.append(
            _pair(label.profile_id, label.posting_id, label.relevant, label.reason, result)
        )
    return {
        "system": system,
        "pairs": len(pairs),
        "strong_is_relevant": _scores(pairs, {"strong"}),
        "strong_or_partial_is_relevant": _scores(pairs, {"strong", "partial"}),
        "by_pair": pairs,
    }


def _pair(
    profile_id: str, posting_id: str, relevant: bool, reason: str, result: MatchResult
) -> dict[str, Any]:
    required_missing = [
        m.skill_id for m in result.details.missing if m.importance == "required"
    ] + [m.skill_id for m in result.details.to_strengthen if m.importance == "required"]
    return {
        "profile_id": profile_id,
        "posting_id": posting_id,
        "relevant": relevant,
        "category": result.category,
        "score": result.score,
        "required_not_matched": required_missing,
        "reason": reason,
    }


def _scores(pairs: list[dict[str, Any]], positive: set[str]) -> dict[str, Any]:
    tp = sum(1 for p in pairs if p["category"] in positive and p["relevant"])
    fp = sum(1 for p in pairs if p["category"] in positive and not p["relevant"])
    fn = sum(1 for p in pairs if p["category"] not in positive and p["relevant"])
    tn = len(pairs) - tp - fp - fn
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "accuracy": (tp + tn) / len(pairs) if pairs else None,
    }


def _pct(value: float | None) -> str:
    return "–" if value is None else f"{100 * value:.0f} %"


def markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Matching results: {report['system']}",
        "",
        f"Written by `python -m eval.match --system {report['system']}` over "
        f"{report['pairs']} labeled pairs (`eval/data/opportunities/relevance.json`).",
        "",
        "| Counted as relevant | Precision | Recall | Accuracy | TP | FP | FN | TN |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, key in (("strong", "strong_is_relevant"), ("strong or partial",
                      "strong_or_partial_is_relevant")):  # fmt: skip
        s = report[key]
        lines.append(
            f"| {name} | {_pct(s['precision'])} | {_pct(s['recall'])} | {_pct(s['accuracy'])} "
            f"| {s['tp']} | {s['fp']} | {s['fn']} | {s['tn']} |"
        )
    lines += [
        "",
        "## Every pair",
        "",
        "| Profile | Posting | Label | Category | Score | Required not matched | Label's reason |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in report["by_pair"]:
        label = "relevant" if p["relevant"] else "not relevant"
        lines.append(
            f"| {p['profile_id']} | {p['posting_id']} | {label} | {p['category']} "
            f"| {p['score']:.2f} | {', '.join(p['required_not_matched']) or '–'} | {p['reason']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.match", description=__doc__)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    report = run(args.system)
    args.out.mkdir(parents=True, exist_ok=True)
    name = f"matching-{args.system}"
    (args.out / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / f"{name}.md").write_text(markdown(report), encoding="utf-8")
    s = report["strong_is_relevant"]
    print(f"{name}: precision {_pct(s['precision'])}, recall {_pct(s['recall'])} -> {name}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
