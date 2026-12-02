"""Runs one version of SkillGraph on every test profile and scores it (M4.7, M9.1).

    cd backend && uv run python -m eval.run --system baseline
    cd backend && LLM_MODE=live uv run python -m eval.run --system multi --only ollama

Writes `eval/results/<system>.json` (every number, per profile and in total) and
`eval/results/<system>.md` (the same as tables, eval/tables.py). Three parts, the quality
ones in total and per CV language:
1. **Skills found** (the profile job): precision, recall and F1 for the skills, and
   accuracy for status and confidence (eval/scoring.py).
2. **Matching** (the "Find internships" job on the profile's labeled postings,
   eval/ranking.py): precision@1, precision@2, and the precision of `strong`.
3. **Operations** (eval/jobs.py): completion rate, failure rate, time, LLM calls and
   tokens, money, and the coordination overhead per matched posting.

`--system`:
- `baseline`: System A, the rules, for both jobs. No LLM.
- `single`: System B (M8.5). Matching only: B has no profile job of its own (D-038).
- `multi`: System C, the Profile and Evidence Agents, then the "Find internships" agents.
- `agents`: System C's profile job alone (the M6 checkpoint, M6.6).
The agents' systems need a live model (`LLM_MODE=live` or `record`); `--only
ollama|gemini` picks one provider. Matching starts from the rules' profile for every
system, so it compares the matching job alone (D-038).

Other options:
- `--profiles p01,p12`: only these profiles (a quick check). Written as `<system>-subset.*`
  so the full results are kept.
- `--private`: score the real profiles in eval/data/private/ instead (D-013). Written as
  `<system>-private.*`, with totals only (no per-profile details), so the files hold
  scores and nothing from a real person and can be committed. No matching: the real
  profiles have no relevance labels.
- `--run N`: one of several runs of the same system (M9.2): written to
  `<out>/runs/<system>-<N>.*`; `python -m eval.summary` turns every run into `final.md`.
- `--inject-failures RATE [--seed S]`: the agents' systems with a share of their LLM
  calls failing (eval/faults.py), for the failure-recovery experiment (M9.3). Written as
  `<system>-<N>-faults<RATE %>.*`; `python -m eval.recovery` compares them with the runs
  without failures. `final.md` leaves them out.
- `--pace SECONDS`: start LLM calls at least this far apart, to stay under a hosted
  model's per-minute limit (eval/quota.py). The waits are left out of the run limits and
  the times, and the report says how long they were (`pacing`).
- `--out`: another folder for the results (tests use it).

Each finished profile is saved as it goes (eval/checkpoint.py): started again with the
same options, an interrupted run carries on where it stopped. If the hosted model's
quota runs out mid-run, the run stops with exit code 2 and keeps only the profiles
finished before it (eval/quota.py): a quota is an account limit, not an agent failure.

A run that fails or stops scores as all missed (no skills, or no ranking), and is
counted in the operations part. Money is $0: both models used are free (D-034).
"""

import argparse
import json
import sys
import time
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

from app.agents.runtime.orchestrator import RetryPolicy
from app.llm.types import Provider
from app.skills.index import SkillIndex
from eval import checkpoint
from eval.baseline import run_baseline
from eval.faults import FaultyProvider
from eval.jobs import JobRun, operations
from eval.labels import LABELS_DIR, PRIVATE_LABELS_DIR, load_labels
from eval.opportunities import load_relevance
from eval.profiles import PRIVATE_PROFILES_DIR, PROFILES_DIR, TestProfile, load_profiles
from eval.quota import QuotaWatch
from eval.ranking import MultiRanking, Ranking, RulesRanking, SingleRanking
from eval.scoring import (
    ProfileRanking,
    ProfileScore,
    SystemSkill,
    ranking_total,
    score_profile,
    score_ranking,
    total,
)
from eval.tables import markdown

RESULTS_DIR = Path(__file__).parent / "results"
SYSTEMS = ("agents", "baseline", "multi", "single")
USES_LLM = ("agents", "multi", "single")
QUOTA_STOPPED = 2
"""Exit code when the model's quota ran out (eval/quota.py): run again later."""
RETRY: RetryPolicy | None = None
"""The agents' steps' retry policy (None: the app's, 3 attempts). Tests remove the waits."""

Extract = Callable[[TestProfile, SkillIndex], tuple[list[SystemSkill], JobRun]]
Rank = Callable[[TestProfile], Ranking]


def make_provider(only: str | None) -> Provider:
    """The configured LLM provider (tests replace it with a recorded fake)."""
    from app.config import get_settings
    from app.llm.factory import build_provider

    return build_provider(get_settings(), only=only)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--private", action="store_true", help="score the real profiles")
    parser.add_argument("--profiles", help="only these profile ids, comma-separated")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    parser.add_argument("--only", choices=["gemini", "ollama"], help="agents: one provider")
    parser.add_argument("--run", type=int, help="run number: results go to <out>/runs/")
    parser.add_argument(
        "--inject-failures", type=float, metavar="RATE", help="fail this share of LLM calls"
    )
    parser.add_argument("--seed", type=int, default=0, help="which calls fail (with RATE)")
    parser.add_argument(
        "--pace", type=float, default=0.0, metavar="SECONDS", help="start LLM calls this far apart"
    )
    args = parser.parse_args(argv)

    profiles = load_profiles(PRIVATE_PROFILES_DIR if args.private else PROFILES_DIR)
    labels = {
        lab.profile_id: lab
        for lab in load_labels(PRIVATE_LABELS_DIR if args.private else LABELS_DIR)
    }
    if args.profiles:
        wanted = args.profiles.split(",")
        unknown = sorted(set(wanted) - {p.id for p in profiles})
        if unknown:
            print(f"Unknown profiles: {unknown}", file=sys.stderr)
            return 1
        profiles = [p for p in profiles if p.id in wanted]
    unlabeled = [p.id for p in profiles if p.id not in labels]
    if not profiles or unlabeled:
        print(f"No profiles, or profiles without labels: {unlabeled}", file=sys.stderr)
        return 1

    watch = (
        QuotaWatch(make_provider(args.only), min_interval=args.pace)
        if args.system in USES_LLM
        else None
    )
    provider: Provider | None = watch
    faulty = None
    if args.inject_failures is not None:
        if provider is None:
            print("--inject-failures needs a system with agents", file=sys.stderr)
            return 1
        provider = faulty = FaultyProvider(provider, rate=args.inject_failures, seed=args.seed)
    clock = watch.clock if watch is not None else time.monotonic
    extract = _extractor(args.system, provider, clock)
    rank = None if args.private else _ranker(args.system, provider, clock)
    index = SkillIndex.from_csv()
    relevance: dict[str, dict[str, bool]] = {}
    for label in load_relevance():
        relevance.setdefault(label.profile_id, {})[label.posting_id] = label.relevant

    out = args.out / "runs" if args.run is not None else args.out
    name = args.system + (f"-{args.run}" if args.run is not None else "")
    if faulty is not None:
        name += f"-faults{round(100 * faulty.rate)}"
    name += ("-private" if args.private else "") + ("-subset" if args.profiles else "")
    partial = out / f"{name}.partial.jsonl"
    done = checkpoint.load(partial)
    for profile in profiles:
        if profile.id in done:
            continue
        score = ranking = None
        jobs_now: list[JobRun] = []
        limited_before = watch.rate_limited if watch is not None else 0
        answered_before = dict(watch.answered_by) if watch is not None else {}
        if extract is not None:
            skills, job = extract(profile, index)
            score = score_profile(labels[profile.id], skills)
            jobs_now.append(job)
        if rank is not None:
            ranked = rank(profile)
            ranking = score_ranking(
                profile.id, ranked.posting_ids, ranked.categories, relevance[profile.id]
            )
            jobs_now.append(ranked.job)
        if watch is not None and watch.rate_limited > limited_before:
            print(
                f"{profile.id}: stopped, {watch.name} is rate limited (quota used up?). "
                f"{len(done)} profiles kept; run the same command again later to carry on. "
                f"The provider said: {watch.last_limit}",
                file=sys.stderr,
            )
            return QUOTA_STOPPED
        answered = (
            {
                k: n - answered_before.get(k, 0)
                for k, n in watch.answered_by.items()
                if n > answered_before.get(k, 0)
            }
            if watch is not None
            else {}
        )
        done[profile.id] = checkpoint.ProfileDone(profile.id, score, ranking, jobs_now, answered)
        checkpoint.save(partial, done[profile.id])
        if provider is not None:  # agents' runs take minutes: show progress
            jobs_text = ", ".join(f"{j.job} {j.status}" for j in jobs_now)
            calls_text = ", ".join(f"{m} {n}" for m, n in answered.items())
            print(f"{profile.id}: {jobs_text} ({calls_text})", flush=True)

    ordered = [done[p.id] for p in profiles]
    scores: list[ProfileScore] = [d.score for d in ordered if d.score is not None]
    rankings: list[ProfileRanking] = [d.ranking for d in ordered if d.ranking is not None]
    jobs: list[JobRun] = [j for d in ordered for j in d.jobs]

    language = {p.id: p.language for p in profiles}
    report: dict[str, Any] = {
        "system": args.system,
        "run": args.run,
        "date": date.today().isoformat(),
        "profiles_scored": len(profiles),
        "private": args.private,
        "models": _models(args.only) if provider is not None else "rules (no LLM)",
        "faults": None
        if faulty is None
        else {
            "rate": faulty.rate,
            "seed": args.seed,
            "calls": faulty.calls,
            "injected": faulty.injected,
        },
        "pacing": None
        if watch is None or not args.pace
        else {"seconds_between_calls": args.pace, "seconds_waited": round(watch.waited, 1)},
        "answered_by": _answered_by(ordered, private=args.private)
        if provider is not None
        else None,
        "extraction": _extraction(scores, language, private=args.private) if scores else None,
        "matching": _matching(rankings, language, relevance) if rankings else None,
        "operations": operations(jobs, details=not args.private),
    }

    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / f"{name}.md").write_text(markdown(report, name), encoding="utf-8")
    partial.unlink(missing_ok=True)
    print(_headline(name, report) + f" -> {out / name}.md")
    return 0


def _answered_by(done: list[checkpoint.ProfileDone], *, private: bool) -> dict[str, Any]:
    """Which `provider:model` answered how many LLM calls, in total and per profile."""
    total: dict[str, int] = {}
    for d in done:
        for model, n in d.answered_by.items():
            total[model] = total.get(model, 0) + n
    out: dict[str, Any] = {"total": dict(sorted(total.items()))}
    if not private:
        out["profiles"] = {d.profile_id: d.answered_by for d in done}
    return out


def _extractor(
    system: str, provider: Provider | None, clock: Callable[[], float]
) -> Extract | None:
    if system == "single":
        return None
    if system == "baseline":

        def rules(profile: TestProfile, index: SkillIndex) -> tuple[list[SystemSkill], JobRun]:
            started = time.monotonic()
            skills = run_baseline(profile, index)
            seconds = round(time.monotonic() - started, 1)
            return skills, JobRun(profile.id, "profile", "succeeded", seconds=seconds)

        return rules

    from eval.agents import AgentSystem

    assert provider is not None
    agents = AgentSystem(provider, retry=RETRY, clock=clock)

    def with_agents(profile: TestProfile, index: SkillIndex) -> tuple[list[SystemSkill], JobRun]:
        skills = agents(profile, index)
        return skills, agents.runs[-1]

    return with_agents


def _ranker(system: str, provider: Provider | None, clock: Callable[[], float]) -> Rank | None:
    if system == "agents":
        return None
    if system == "baseline":
        return RulesRanking()
    assert provider is not None
    ranking = SingleRanking if system == "single" else MultiRanking
    return ranking(provider, retry=RETRY, clock=clock)


def _extraction(
    scores: list[ProfileScore], language: Mapping[str, str], *, private: bool
) -> dict[str, Any]:
    langs = sorted({language[s.profile_id] for s in scores})
    out: dict[str, Any] = {
        "total": total(scores).summary(),
        "by_language": {
            lang: total([s for s in scores if language[s.profile_id] == lang]).summary()
            for lang in langs
        },
    }
    if not private:
        out["profiles"] = [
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
    return out


def _matching(
    rankings: list[ProfileRanking],
    language: Mapping[str, str],
    relevance: dict[str, dict[str, bool]],
) -> dict[str, Any]:
    langs = sorted({language[r.profile_id] for r in rankings})
    return {
        "total": ranking_total(rankings).summary(),
        "by_language": {
            lang: ranking_total([r for r in rankings if language[r.profile_id] == lang]).summary()
            for lang in langs
        },
        "profiles": [
            {
                "profile_id": r.profile_id,
                "language": language[r.profile_id],
                **r.summary(),
                "ranked": r.ranked,
                "categories": r.categories,
                "relevant": [relevance[r.profile_id][p] for p in r.ranked],
            }
            for r in rankings
        ],
    }


def _models(only: str | None) -> str:
    from app.config import get_settings

    s = get_settings()
    if only:
        return {"gemini": s.gemini_model, "ollama": s.ollama_model}[only]
    return f"{s.llm_providers} ({s.gemini_model}, {s.ollama_model})"


def _headline(name: str, report: dict[str, Any]) -> str:
    parts = []
    if report["extraction"]:
        t = report["extraction"]["total"]
        parts.append(f"skills F1 {t['f1']:.2f}")
    if report["matching"]:
        m = report["matching"]["total"]
        parts.append(f"precision@1 {m['precision_at_1']:.2f}")
    ops = report["operations"]
    parts.append(f"completed {ops['jobs_completed']}/{ops['jobs_run']}")
    return f"{name}: " + ", ".join(parts)


if __name__ == "__main__":
    sys.exit(main())
