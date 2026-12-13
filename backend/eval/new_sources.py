"""A small check of the new sources (M12.9): certificates (checked, mismatched, unchecked
links), a portfolio website and a LinkedIn export, run through the rules and through the
AI agents, on the made-up profiles in eval/data/new_sources/.

    cd backend && uv run python -m eval.new_sources --system rules
    cd backend && LLM_MODE=live uv run python -m eval.new_sources --system agents --pace 5

Each profile lists the skills its new sources should give (`expected`), skills they must
not give (`must_not_find`), and for a few skills the status and confidence the evidence
model says (`expected_status`, e.g. a checked AWS certificate is claimed · high, D-043).
Writes `eval/results/new-sources-<system>.json` and `.md`: per profile, what was found,
what was missed, what shouldn't have been found, and each skill's status. Not part of the
main evaluation (eval/run.py): its profiles have no hand-labeled answers (labels/), only
these few expectations.
"""

import argparse
import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.llm.types import Provider
from app.services.build_profile_workflow import (
    GOOD_ENDINGS,
    LIMITS,
    AgentSource,
    run_profile_agents,
)
from app.skills.certificate_finder import find_in_certificate
from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.judge import judge
from app.skills.portfolio_finder import find_in_portfolio
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy
from eval.quota import QuotaWatch

DATA = Path(__file__).parent / "data" / "new_sources"
RESULTS = Path(__file__).parent / "results"


@dataclass
class Case:
    sources: list[AgentSource]
    findings: dict[uuid.UUID, list[Finding]]


def load_profiles() -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("n*.json"))]


def portfolio_text(pages: list[dict[str, Any]]) -> str:
    """As app/services/portfolio_imports.py keeps it: each heading and text, one per line."""
    return "\n".join(
        line
        for page in pages
        for s in page["sections"]
        for line in (s["heading"], s["text"])
        if line
    )


def build_case(profile: dict[str, Any], index: SkillIndex) -> Case:
    language = profile["language"]
    sources: list[AgentSource] = []
    findings: dict[uuid.UUID, list[Finding]] = {}

    def add(kind: str, text: str, found: list[Finding]) -> None:
        source = AgentSource(id=uuid.uuid4(), kind=kind, text=text, language=language)
        sources.append(source)
        findings[source.id] = found

    if profile.get("cv_text"):
        add("cv", profile["cv_text"], find_in_cv(profile["cv_text"], index, cv_language=language))
    if profile.get("linkedin_text"):
        text = profile["linkedin_text"]
        add("linkedin_pdf", text, find_in_cv(text, index, cv_language=language))
    for cert in profile.get("certificates", []):
        found = find_in_certificate(
            cert["title"], cert["text"], index, link_status=cert["link_status"]
        )
        add("certificate", cert["text"], found)
    if profile.get("portfolio"):
        pages = profile["portfolio"]["pages"]
        add("portfolio", portfolio_text(pages), find_in_portfolio(pages, index))
    return Case(sources, findings)


def rules_skills(case: Case) -> dict[str, tuple[str, str]]:
    links: dict[str, list[Link]] = {}
    for source in case.sources:
        for n, f in enumerate(case.findings[source.id]):
            judged = judge(f.type, f.quote, f.location)
            for skill_id in f.skill_ids:
                links.setdefault(skill_id, []).append(
                    Link(
                        evidence_id=f"{source.id}-{n}",
                        source_id=str(source.id),
                        type=f.type,
                        judgement=judged.judgement,
                        reason_code=judged.reason_code,
                        location=f.location,
                    )  # fmt: skip
                )
    return {s: _state(compute(ls)) for s, ls in sorted(links.items())}


def agents_skills(case: Case, provider: Provider, language: str) -> dict[str, tuple[str, str]]:
    budget = RunBudget(LIMITS)
    run = run_profile_agents(
        case.sources,
        case.findings,
        catalogue_from_taxonomy(read_taxonomy()),
        llm=budget.client(provider),
        budget=budget,
        language=language,  # type: ignore[arg-type]
        run_id=uuid.uuid4(),
    )
    if run.outcome.status not in GOOD_ENDINGS:
        return {}
    drafts = {d.draft_id: d for d in run.drafts}
    out: dict[str, tuple[str, str]] = {}
    for skill_id, judged in sorted(run.links.items()):
        links = [
            Link(
                evidence_id=j.evidence_id,
                source_id=str(drafts[j.evidence_id].source_id),
                type=drafts[j.evidence_id].finding.type,
                judgement=j.judgement,
                reason_code=j.reason_code,
                location=drafts[j.evidence_id].finding.location,
            )  # fmt: skip
            for j in judged
            if j.evidence_id in drafts
        ]
        if links:
            out[skill_id] = _state(compute(links))
    return out


def _state(result: Any) -> tuple[str, str]:
    return (result.status, result.confidence)


def score(profile: dict[str, Any], skills: dict[str, tuple[str, str]]) -> dict[str, Any]:
    expected, forbidden = set(profile["expected"]), set(profile["must_not_find"])
    statuses = {s: list(v) for s, v in profile.get("expected_status", {}).items()}
    return {
        "id": profile["id"],
        "language": profile["language"],
        "found": sorted(expected & skills.keys()),
        "missed": sorted(expected - skills.keys()),
        "wrongly_found": sorted(forbidden & skills.keys()),
        "status_right": sorted(s for s, v in statuses.items() if list(skills.get(s, ())) == v),
        "status_wrong": {
            s: {"expected": v, "got": list(skills.get(s, ()))}
            for s, v in statuses.items()
            if list(skills.get(s, ())) != v
        },
        "skills": {s: list(v) for s, v in skills.items()},
    }


def totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    expected = sum(len(r["found"]) + len(r["missed"]) for r in rows)
    statuses = sum(len(r["status_right"]) + len(r["status_wrong"]) for r in rows)
    return {
        "recall": round(sum(len(r["found"]) for r in rows) / expected, 3) if expected else None,
        "wrongly_found": sum(len(r["wrongly_found"]) for r in rows),
        "status_accuracy": round(sum(len(r["status_right"]) for r in rows) / statuses, 3)
        if statuses
        else None,
    }


def markdown(system: str, report: dict[str, Any]) -> str:
    t = report["totals"]
    lines = [
        f"# New sources (M12.9): {system}",
        "",
        f"Recall of the expected skills: {t['recall']} · wrongly found: {t['wrongly_found']}"
        f" · status and confidence right: {t['status_accuracy']}",
        "",
        "| Profile | Found | Missed | Wrongly found | Status wrong |",
        "|---|---|---|---|---|",
    ]
    for r in report["profiles"]:
        wrong = ", ".join(
            f"{s} ({' · '.join(v['got']) or 'none'})" for s, v in r["status_wrong"].items()
        )
        lines.append(
            f"| {r['id']} ({r['language']}) | {', '.join(r['found'])} | {', '.join(r['missed'])}"
            f" | {', '.join(r['wrongly_found'])} | {wrong} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=["rules", "agents"], required=True)
    parser.add_argument("--only", choices=["gemini", "ollama"])
    parser.add_argument("--pace", type=float, default=0.0)
    args = parser.parse_args(argv)
    index = SkillIndex.from_csv()
    provider: Provider | None = None
    if args.system == "agents":
        from eval.run import make_provider

        provider = QuotaWatch(make_provider(args.only), min_interval=args.pace)
    rows = []
    started = time.monotonic()
    for profile in load_profiles():
        case = build_case(profile, index)
        skills = (
            rules_skills(case)
            if provider is None
            else agents_skills(case, provider, profile["language"])
        )
        rows.append(score(profile, skills))
    report = {
        "system": args.system,
        "profiles": rows,
        "totals": totals(rows),
        "seconds": round(time.monotonic() - started, 1),
    }
    if isinstance(provider, QuotaWatch):
        report["answered_by"] = provider.answered_by
    RESULTS.mkdir(exist_ok=True)
    name = f"new-sources-{args.system}"
    (RESULTS / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (RESULTS / f"{name}.md").write_text(markdown(args.system, report), encoding="utf-8")
    print(markdown(args.system, report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
