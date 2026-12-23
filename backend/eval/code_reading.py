"""How well SkillGraph reads code (M18.6): the made-up repos of eval/data/code_repos/, run
through the rules or through the AI agents, with and without their code files.

    cd backend && uv run python -m eval.code_reading --system rules
    cd backend && LLM_MODE=live uv run python -m eval.code_reading --system agents \
        --only gemini --pace 5

Writes `eval/results/code-reading-<system>.json` and `.md`: the expected skills found and
missed, how many were judged right, the wrong and the forbidden ones (eval/code_scoring.py).
"Without code" is what SkillGraph could say before M18. `--cases c01,c04` runs only those
and writes `code-reading-<system>-subset.*`. There is no CV: only the repos are checked.

A student whose run failed (the model's provider was down) scores as all missed. `--again`
runs only those again and puts them in the saved results, which name them (`run_again`).
Results that finished are never run again.

`--held-out` runs eval/data/code_repos_heldout/ instead and writes
`code-reading-heldout-<system>.*`: repos written and labelled by an author who hadn't seen
the finder. Don't change the finder because of them, or they stop being a fair check.

The agents run in the app's own workflow (`run_profile_agents`): the rules decide the facts and
the clear code, the Evidence Agent the doubtful code (D-049). Some students need no call.
If the model's quota runs out, the run stops with exit code 2 and writes nothing
(eval/quota.py). Not part of the main evaluation (eval/run.py).
"""

import argparse
import json
import sys
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.limits import RunBudget
from app.agents.runtime.orchestrator import RetryPolicy
from app.services.build_profile_workflow import (
    GOOD_ENDINGS,
    LIMITS,
    AgentSource,
    run_profile_agents,
)
from app.services.profile_save import (
    EvidenceDraft,
    JudgedLink,
    drafts_of,
    evidence_by_skill,
    rules_judgements,
)
from app.skills.code_finder import limit_code_findings
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.repo_finder import find_in_repo
from app.skills.status_rules import Link, compute
from app.skills.taxonomy import read_taxonomy
from eval.baseline import EVAL_DATE
from eval.code_cases import CASES_DIR, HELD_OUT_DIR, CodeCase, load_cases, without_code
from eval.code_scoring import FoundSkill, markdown, score, totals
from eval.jobs import JobRun
from eval.quota import QuotaWatch

RESULTS_DIR = Path(__file__).parent / "results"
QUOTA_STOPPED = 2
RETRY: RetryPolicy | None = None
"""The agents' steps' retry policy (None: the app's, 3 attempts). Tests remove the waits."""


def findings_of(case: CodeCase, index: SkillIndex) -> dict[uuid.UUID, list[Finding]]:
    """What the finders give for each repo, limited over all of them as in the app
    (app/services/source_findings.py)."""
    username = case.github.username
    return limit_code_findings(
        {
            uuid.uuid4(): find_in_repo(repo, index, github_username=username, today=EVAL_DATE)
            for repo in case.github.repos
        }
    )


def rules_skills(case: CodeCase, index: SkillIndex) -> dict[str, FoundSkill]:
    drafts = drafts_of(findings_of(case, index))
    links = {s: rules_judgements(items) for s, items in evidence_by_skill(drafts).items()}
    return _skills(drafts, links)


def agents_skills(
    case: CodeCase, index: SkillIndex, provider: QuotaWatch
) -> tuple[dict[str, FoundSkill], JobRun]:
    findings = findings_of(case, index)
    budget = RunBudget(LIMITS, clock=provider.clock)
    started = provider.clock()
    run = run_profile_agents(
        [AgentSource(id=i, kind="github_repo", text="", language=None) for i in findings],
        findings,
        catalogue_from_taxonomy(read_taxonomy()),
        llm=budget.client(provider),
        budget=budget,
        language=case.language,
        run_id=uuid.uuid4(),
        retry=RETRY,
    )
    job = JobRun.of(case.id, "profile", run.outcome, budget, provider.clock() - started)
    links = run.links if run.outcome.status in GOOD_ENDINGS else {}
    return _skills(run.drafts, links), job


def _skills(
    drafts: list[EvidenceDraft], links: dict[str, list[JudgedLink]]
) -> dict[str, FoundSkill]:
    """Each skill, `supports` when the app's status rules make it demonstrated: only repos
    are read here, and their only supporting types are work types."""
    by_id = {d.draft_id: d for d in drafts}
    out = {}
    for skill_id, judged in sorted(links.items()):
        of_skill = [_link(by_id[j.evidence_id], j) for j in judged if j.evidence_id in by_id]
        demonstrated = compute(of_skill).status == "demonstrated"
        out[skill_id] = FoundSkill(
            judgement="supports" if demonstrated else "weak",
            basis=sorted({f"{link.type} {link.reason_code}" for link in of_skill}),
        )
    return out


def _link(draft: EvidenceDraft, judged: JudgedLink) -> Link:
    return Link(
        evidence_id=draft.draft_id,
        source_id=str(draft.source_id),
        type=draft.finding.type,
        judgement=judged.judgement,
        reason_code=judged.reason_code,
        location=draft.finding.location,
    )


def _add_earlier(report: dict[str, Any], earlier: dict[str, Any]) -> None:
    """Puts the new results in the earlier report's place for the same students (`--again`),
    with the calls and the time of both."""
    new = {r["id"]: r for r in report["cases"]}
    report["run_again"] = sorted({*earlier.get("run_again", []), *new})
    report["cases"] = [new.get(r["id"], r) for r in earlier["cases"]]
    report["cases_without_code"] = earlier["cases_without_code"]
    report["before"] = earlier["before"]
    report["after"] = totals(report["cases"])
    for key in ("llm_calls", "tokens_in", "tokens_out"):
        report[key] += earlier[key]
    report["seconds"] = round(report["seconds"] + earlier["seconds"], 1)
    report["answered_by"] = dict(Counter(report["answered_by"]) + Counter(earlier["answered_by"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.code_reading", description=__doc__)
    parser.add_argument("--system", choices=["rules", "agents"], required=True)
    parser.add_argument("--only", choices=["gemini", "ollama"], help="agents: one provider")
    parser.add_argument("--pace", type=float, default=0.0, metavar="SECONDS")
    parser.add_argument("--cases", help="only these ids, comma-separated")
    parser.add_argument("--again", action="store_true", help="agents: only the failed cases")
    parser.add_argument("--held-out", action="store_true", help="the independent repos")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    held_out = "heldout-" if args.held_out else ""
    name = f"code-reading-{held_out}{args.system}" + ("-subset" if args.cases else "")

    cases = load_cases(HELD_OUT_DIR if args.held_out else CASES_DIR)
    earlier: dict[str, Any] | None = None
    if args.again:
        earlier = json.loads((args.out / f"{name}.json").read_text(encoding="utf-8"))
        failed = {r["id"] for r in earlier["cases"] if r.get("ending") == "failed"}
        cases = [c for c in cases if c.id in failed]
    if args.cases:
        wanted = set(args.cases.split(","))
        if unknown := sorted(wanted - {c.id for c in cases}):
            print(f"Unknown cases: {unknown}", file=sys.stderr)
            return 1
        cases = [c for c in cases if c.id in wanted]
    index = SkillIndex.from_csv()
    watch: QuotaWatch | None = None
    if args.system == "agents":
        from eval.run import make_provider

        watch = QuotaWatch(make_provider(args.only), min_interval=args.pace)

    before = [score(case, rules_skills(without_code(case), index)) for case in cases]
    after: list[dict[str, Any]] = []
    jobs: list[JobRun] = []
    started = time.monotonic()
    for case in cases:
        if watch is None:
            after.append(score(case, rules_skills(case, index)))
            continue
        skills, job = agents_skills(case, index, watch)
        if watch.rate_limited:
            print(
                f"{case.id}: stopped, {watch.name} is rate limited (quota used up?). Nothing "
                f"was written. The provider said: {watch.last_limit}",
                file=sys.stderr,
            )
            return QUOTA_STOPPED
        jobs.append(job)
        after.append({**score(case, skills), "ending": job.status})
        print(f"{case.id}: {job.status}, {job.llm_calls} calls, {job.seconds} s", flush=True)

    report: dict[str, Any] = {
        "system": args.system,
        "held_out": args.held_out,
        "before": totals(before),
        "after": totals(after),
        "seconds": round(sum(j.seconds for j in jobs) if jobs else time.monotonic() - started, 1),
        "cases": after,
        "cases_without_code": before,
    }
    if watch is not None:
        report["llm_calls"] = sum(j.llm_calls for j in jobs)
        report["tokens_in"] = sum(j.tokens_in for j in jobs)
        report["tokens_out"] = sum(j.tokens_out for j in jobs)
        report["answered_by"] = dict(watch.answered_by)
        if earlier is not None:
            _add_earlier(report, earlier)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / f"{name}.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
