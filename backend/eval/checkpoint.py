"""Saves an evaluation run profile by profile, so a run that was interrupted carries on
where it stopped (M9.2). A full run of the agents' systems takes hours on a local model.

While a run is going, `<name>.partial.jsonl` (next to its results) gets one line per
finished profile: its skills score, its ranking score and its jobs. Started again with
the same options, the run reads that file and skips those profiles. When every profile
is done, eval/run.py writes the results and deletes the file.

A profile cut off halfway is run again from its start, so its numbers are always from
one go.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from eval.jobs import JobRun
from eval.scoring import ProfileRanking, ProfileScore


@dataclass(frozen=True)
class ProfileDone:
    profile_id: str
    score: ProfileScore | None
    ranking: ProfileRanking | None
    jobs: list[JobRun]
    answered_by: dict[str, int] = field(default_factory=dict)
    """`provider:model` -> LLM calls it answered for this profile (eval/quota.py)."""


def load(path: Path) -> dict[str, ProfileDone]:
    """The finished profiles of an earlier try, by id (none if there was no earlier try)."""
    if not path.exists():
        return {}
    done = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        done[d["profile_id"]] = ProfileDone(
            profile_id=d["profile_id"],
            score=ProfileScore.model_validate(d["score"]) if d["score"] else None,
            ranking=ProfileRanking.model_validate(d["ranking"]) if d["ranking"] else None,
            jobs=[JobRun(**j) for j in d["jobs"]],
            answered_by=d.get("answered_by", {}),
        )
    return done


def save(path: Path, done: ProfileDone) -> None:
    """Adds one finished profile to the file."""
    line = {
        "profile_id": done.profile_id,
        "score": done.score.model_dump() if done.score else None,
        "ranking": done.ranking.model_dump() if done.ranking else None,
        "jobs": [asdict(j) for j in done.jobs],
        "answered_by": done.answered_by,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
