"""Try the M6.1 prompts on their golden examples with a real model (throwaway, M6.1).

    cd backend && uv run python ../spikes/prompts/try_prompts.py [--only ollama] [--agent profile]

Each example goes through the real agent loop (app/agents/runtime/loop.py): the prompt
from docs/design/prompts/<agent>.prompt.txt as the instructions, the example as the
context, the id checks of M5.2. The answer is compared with the expected one and the
differences printed; everything is saved to spikes/prompts/results/<provider>.json (rename it to keep a
version: the committed results are ollama_v1 / v2 / v3_profile_only).

Live calls only (nothing recorded). The examples are made up, so nothing personal leaves
the machine; with `--only ollama` nothing leaves it at all. The answer shapes here are
drafts for M6.2 / M6.3, described in docs/design/prompts/*.md.
"""

# ruff: noqa: E402, E501  (throwaway: sys.path set before the app imports; long lines)
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Literal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from pydantic import BaseModel

from app.agents.runtime.definition import AgentDefinition
from app.agents.runtime.errors import AgentError
from app.agents.runtime.loop import run_agent
from app.agents.runtime.refs import EvidenceRef, SkillRef
from app.config import get_settings
from app.db.values import Judgement
from app.llm.errors import LLMError
from app.llm.factory import build_client
from app.skills.status_rules import Link, compute

PROMPTS = ROOT / "docs" / "design" / "prompts"
RESULTS = Path(__file__).resolve().parent / "results"
ARABIC = re.compile(r"[؀-ۿ]")


class Finding(BaseModel):
    skill_id: SkillRef
    evidence_type: Literal[
        "cv_skills_list",
        "cv_summary",
        "cv_experience",
        "cv_project",
        "cv_education",
        "manual_project",
    ]
    quote: str
    section: str | None = None


class Findings(BaseModel):
    findings: list[Finding]


class LinkJudgement(BaseModel):
    evidence_id: EvidenceRef
    judgement: Judgement
    reason_code: str
    explanation: str


class SkillJudgement(BaseModel):
    skill_id: SkillRef
    judgements: list[LinkJudgement]


def skill_list() -> list[str]:
    rows = csv.DictReader((ROOT / "backend/app/skills/data/skills.csv").open(encoding="utf-8"))
    return [f"{r['id']}: {r['name_en']}" for r in rows]


def try_profile(llm: Any, example: dict[str, Any], skills: list[str]) -> dict[str, Any]:
    definition = AgentDefinition(
        name="profile",
        instructions=(PROMPTS / "profile_agent.prompt.txt").read_text(encoding="utf-8"),
        answer_model=Findings,
    )
    result = run_agent(
        definition,
        task="find_skills",
        context={"source": example["source"], "skill_list": skills},
        language=example["answer_language"],
        llm=llm,
        known_refs={"skill": [s.split(":")[0] for s in skills]},
    )
    got = {(f.skill_id, f.evidence_type) for f in result.answer.findings}
    want = {(f["skill_id"], f["evidence_type"]) for f in example["expected"]["findings"]}
    text = example["source"]["text"]
    return {
        "answer": result.answer.model_dump(),
        "missing": sorted(want - got),
        "extra": sorted(got - want),
        "forbidden": sorted({s for s, _ in got} & set(example["must_not_find"])),
        "bad_quotes": [f.quote for f in result.answer.findings if f.quote not in text],
        "tokens": result.total_tokens,
    }


def try_evidence(llm: Any, example: dict[str, Any]) -> dict[str, Any]:
    definition = AgentDefinition(
        name="evidence",
        instructions=(PROMPTS / "evidence_agent.prompt.txt").read_text(encoding="utf-8"),
        answer_model=SkillJudgement,
    )
    result = run_agent(
        definition,
        task="judge_skill",
        context={"skill_id": example["skill_id"], "evidence": example["evidence"]},
        language=example["answer_language"],
        llm=llm,
        known_refs={
            "skill": [example["skill_id"]],
            "evidence": [e["evidence_id"] for e in example["evidence"]],
        },
    )
    answer = result.answer
    want = {
        j["evidence_id"]: (j["judgement"], j["reason_code"])
        for j in example["expected"]["judgements"]
    }
    got = {j.evidence_id: (j.judgement, j.reason_code) for j in answer.judgements}
    texts = [j.explanation for j in answer.judgements]
    by_id = {e["evidence_id"]: e for e in example["evidence"]}
    computed = compute(
        [
            Link(
                evidence_id=j.evidence_id,
                source_id=by_id[j.evidence_id]["source_id"],
                type=by_id[j.evidence_id]["type"],
                judgement=j.judgement,
                reason_code=j.reason_code,
                location=by_id[j.evidence_id]["location"],
            )
            for j in answer.judgements
            if j.evidence_id in by_id
        ]
    )
    arabic = all(ARABIC.search(t) for t in texts)
    language_ok = (
        arabic if example["answer_language"] == "ar" else not any(ARABIC.search(t) for t in texts)
    )
    return {
        "answer": answer.model_dump(),
        "judgement_diffs": {
            k: {"want": want.get(k), "got": got.get(k)}
            for k in want.keys() | got.keys()
            if want.get(k) != got.get(k)
        },
        "status_ok": (computed.status, computed.confidence)
        == (example["expected"]["status"], example["expected"]["confidence"]),
        "status": f"{computed.status}/{computed.confidence} (computed)",
        "language_ok": language_ok,
        "tokens": result.total_tokens,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="ollama", help="gemini or ollama (default ollama)")
    parser.add_argument("--agent", choices=["profile", "evidence", "both"], default="both")
    args = parser.parse_args()
    settings = get_settings().model_copy(update={"llm_mode": "live"})
    llm = build_client(settings, only=args.only)
    skills = skill_list()
    out: dict[str, Any] = {"provider": args.only, "results": []}

    agents = ["profile", "evidence"] if args.agent == "both" else [args.agent]
    for agent in agents:
        examples = json.loads((PROMPTS / f"{agent}_examples.json").read_text(encoding="utf-8"))[
            "examples"
        ]
        for example in examples:
            start = time.monotonic()
            try:
                if agent == "profile":
                    outcome = try_profile(llm, example, skills)
                else:
                    outcome = try_evidence(llm, example)
            except (AgentError, LLMError) as err:
                outcome = {"error": f"{type(err).__name__}: {err}"}
            outcome |= {
                "agent": agent,
                "id": example["id"],
                "seconds": round(time.monotonic() - start, 1),
            }
            out["results"].append(outcome)
            print(
                json.dumps({k: v for k, v in outcome.items() if k != "answer"}, ensure_ascii=False)
            )

    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{args.only}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved {path}")


if __name__ == "__main__":
    main()
