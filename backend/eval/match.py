"""Scores a matcher on the labeled profile × posting pairs (M7.3, M7.5).

    cd backend && uv run python -m eval.match --system baseline
    cd backend && LLM_MODE=live uv run python -m eval.match --system agents --only ollama

Both systems get the **same inputs**, so the numbers compare the matching step alone:
the rules build the profile (eval/baseline.py, with each skill's evidence) and the rules
read the posting (app/skills/posting_finder.py).
- `baseline` (System A): the rule-based matcher (app/skills/posting_match.py).
- `agents` (System C's matching, M7.5): the Evidence Agent re-checks weak required
  skills, then the Matching Agent gives the category and the explanation
  (app/services/matching_workflow.py). Needs a live model (`LLM_MODE=live` or `record`).
  The run's language is the profile's (en / fr).

A pair is **predicted relevant** when the category is `strong`; the labels
(eval/data/opportunities/relevance.json) say whether a careful recruiter would shortlist
the profile.

Writes `eval/results/matching-<system>.json` and `.md`: precision (of the pairs called
strong, how many are relevant: the number the slices record), recall, accuracy, the
counts, the same with "strong or partial" counted as relevant, and every pair with its
category, score, label and the label's reason. For `agents`, also the cost, how each
pair was explained (agent, or the rules after a failure), and the explanations.
"""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from app.agents.evidence import EvidenceItem
from app.agents.matching import FinalSkill, MatchSkill
from app.skills.index import SkillIndex
from app.skills.posting_finder import find_requirements
from app.skills.posting_match import MatchResult, ProfileSkill, match_posting, parents_of
from app.skills.status_rules import compute
from app.skills.taxonomy import read_taxonomy
from eval.baseline import baseline_links, found_evidence
from eval.opportunities import load_postings, load_relevance
from eval.profiles import TestProfile

RESULTS_DIR = Path(__file__).parent / "results"
SYSTEMS = ("baseline", "agents")


def match_skills(profile: TestProfile, index: SkillIndex) -> list[MatchSkill]:
    """System A's profile with each skill's evidence: what both matchers start from."""
    found = found_evidence(profile, index)
    out = []
    for skill_id, links in sorted(baseline_links(found).items()):
        computed = compute(links)
        evidence = []
        for link in links:
            finding = found[int(link.evidence_id.removeprefix("e"))][1]
            evidence.append(
                EvidenceItem(
                    evidence_id=link.evidence_id,
                    source_id=link.source_id,
                    type=finding.type,
                    quote=finding.quote,
                    language=finding.language,
                    location=finding.location,
                )
            )
        out.append(
            MatchSkill(
                skill_id=skill_id,
                status=computed.status,
                confidence=computed.confidence,
                evidence=evidence,
            )
        )
    return out


def run(system: str, only: str | None = None) -> dict[str, Any]:
    assert system in SYSTEMS
    from eval.profiles import load_profiles

    index = SkillIndex.from_csv()
    taxonomy = read_taxonomy()
    parents = parents_of((r.child_id, r.parent_id) for r in taxonomy.relations)
    profiles = {p.id: p for p in load_profiles()}
    postings = {p.id: p for p in load_postings()}
    skills: dict[str, list[MatchSkill]] = {}
    agents = _Agents(only, taxonomy) if system == "agents" else None
    pairs = []
    for label in load_relevance():
        profile, posting = profiles[label.profile_id], postings[label.posting_id]
        if profile.id not in skills:
            skills[profile.id] = match_skills(profile, index)
        requirements = find_requirements(posting.description, index)
        if agents is None:
            profile_skills = [
                ProfileSkill(skill_id=s.skill_id, status=s.status, confidence=s.confidence)
                for s in skills[profile.id]
            ]
            result = match_posting(profile_skills, requirements, parents=parents)
            pair = _pair(label.profile_id, label.posting_id, label.relevant, label.reason, result)
        else:
            pair = agents.match(label, profile, skills[profile.id], posting, requirements, parents)
        pairs.append(pair)
        if agents is not None:
            print(f"{label.profile_id} × {label.posting_id}: {pair['category']}", flush=True)
    report: dict[str, Any] = {
        "system": system,
        "pairs": len(pairs),
        "strong_is_relevant": _scores(pairs, {"strong"}),
        "strong_or_partial_is_relevant": _scores(pairs, {"strong", "partial"}),
        "by_pair": pairs,
    }
    if agents is not None:
        report["cost"] = agents.cost(pairs)
    return report


class _Agents:
    """System C's matching on one pair at a time, with its own budget per pair."""

    def __init__(self, only: str | None, taxonomy: Any) -> None:
        from app.agents.profile import catalogue_from_taxonomy
        from app.config import get_settings
        from app.llm.factory import build_provider

        settings = get_settings()
        self.provider = build_provider(settings, only=only)
        self.models = (
            {"gemini": settings.gemini_model, "ollama": settings.ollama_model}[only]
            if only
            else f"{settings.llm_providers} ({settings.gemini_model}, {settings.ollama_model})"
        )
        self.catalogue = catalogue_from_taxonomy(taxonomy)

    def match(
        self,
        label: Any,
        profile: TestProfile,
        skills: list[MatchSkill],
        posting: Any,
        requirements: Any,
        parents: dict[str, set[str]],
    ) -> dict[str, Any]:
        from app.agents.runtime.limits import RunBudget
        from app.services.matching_workflow import LIMITS, PostingInput, match_with_agents

        budget = RunBudget(LIMITS)
        started = time.monotonic()
        run = match_with_agents(
            skills,
            PostingInput(title=posting.title, text=posting.description, requirements=requirements),
            parents=parents,
            catalogue=self.catalogue,
            llm=budget.client(self.provider),
            budget=budget,
            language=profile.language,
            run_id=uuid.uuid4(),
        )
        used = budget.used
        result = run.result or {}
        skills_out = result.get("skills") or []
        assert isinstance(skills_out, list), "the match result's skills are a list"
        final = [FinalSkill.model_validate(s) for s in skills_out]
        not_matched = [
            s.skill_id
            for s in final
            if s.importance == "required" and s.group in ("to_strengthen", "missing")
        ]
        return {
            "profile_id": label.profile_id,
            "posting_id": label.posting_id,
            "relevant": label.relevant,
            "category": result.get("category"),
            "rules_category": run.rules.category,
            "score": run.rules.score,
            "required_not_matched": not_matched,
            "reason": label.reason,
            "run_status": run.outcome.status,
            "explained_by": result.get("explained_by"),
            "rechecked": [r.model_dump() for r in run.rechecked],
            "corrections": result.get("corrections", []),
            "headline": result.get("headline"),
            "explanation": result.get("explanation"),
            "next_step": result.get("next_step"),
            "llm_calls": used.llm_calls,
            "tokens_in": used.tokens_in,
            "tokens_out": used.tokens_out,
            "seconds": round(time.monotonic() - started, 1),
        }

    def cost(self, pairs: list[dict[str, Any]]) -> dict[str, Any]:
        seconds = sum(p["seconds"] for p in pairs)
        return {
            "usd": 0.0,
            "models": self.models,
            "llm_calls": sum(p["llm_calls"] for p in pairs),
            "tokens_in": sum(p["tokens_in"] for p in pairs),
            "tokens_out": sum(p["tokens_out"] for p in pairs),
            "seconds_total": round(seconds, 1),
            "seconds_per_pair": round(seconds / max(len(pairs), 1), 1),
            "explained_by_rules": [_id(p) for p in pairs if p["explained_by"] == "rules"],
            "no_result": [_id(p) for p in pairs if p["category"] is None],
            "rechecks": sum(len(p["rechecked"]) for p in pairs),
            "corrections": sum(len(p["corrections"]) for p in pairs),
        }


def _id(pair: dict[str, Any]) -> str:
    return f"{pair['profile_id']}×{pair['posting_id']}"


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
    agents = report["system"] == "agents"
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
    if agents:
        c = report["cost"]
        lines += [
            "",
            f"**Cost:** {c['models']}, ${c['usd']:.2f}, {c['llm_calls']} LLM calls, "
            f"{c['tokens_in']} tokens in / {c['tokens_out']} out, {c['seconds_total']} s "
            f"({c['seconds_per_pair']} s a pair). {c['rechecks']} skills re-checked by the "
            f"Evidence Agent, {c['corrections']} corrections of the agent's answers. "
            f"Explained by the rules after a failure: {', '.join(c['explained_by_rules']) or '–'}. "
            f"No result (run stopped): {', '.join(c['no_result']) or '–'}.",
        ]
    rules_col = " Rules |" if agents else ""
    head = f"| Profile | Posting | Label | Category |{rules_col} Score | Required not matched |"
    head += " Label's reason |"
    lines += ["", "## Every pair", "", head, "|" + "---|" * (head.count("|") - 1)]
    for p in report["by_pair"]:
        label = "relevant" if p["relevant"] else "not relevant"
        rules = f" {p['rules_category']} |" if agents else ""
        lines.append(
            f"| {p['profile_id']} | {p['posting_id']} | {label} | {p['category'] or '–'} |{rules}"
            f" {p['score']:.2f} | {', '.join(p['required_not_matched']) or '–'} | {p['reason']} |"
        )
    if agents:
        lines += ["", "## Explanations", ""]
        for p in report["by_pair"]:
            lines.append(f"### {p['profile_id']} × {p['posting_id']} · {p['category'] or '–'}")
            if p["explained_by"] == "agent":
                lines += [
                    "",
                    f"> **{p['headline']}**",
                    f"> {p['explanation']}",
                    f"> *{p['next_step']}*",
                    "",
                ]
            else:
                lines += ["", f"(no agent explanation: {p['explained_by'] or p['run_status']})", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.match", description=__doc__)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--only", choices=["gemini", "ollama"], help="agents: one provider")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    report = run(args.system, args.only)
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
