"""Scores one system's skills against the labels (M4.7).

For each profile:
- **Skills:** a system skill is *found* if the labels have that skill id, *wrong* if not;
  a labeled skill the system didn't give is *missed*. Precision = found / (found +
  wrong), recall = found / (found + missed), F1 combines the two.
- Skills the system only inferred from others (`inferred_only`) are *ignored*: the
  labels don't list inferred skills (labeling guide, section 4).
- **Status / confidence accuracy:** the share of found skills whose status (or
  confidence) equals the label's. `None` when nothing was found.

`total` adds the counts of several profiles first, then divides (micro-average), so a
profile with many skills weighs more than one with few.
"""

from pydantic import BaseModel

from app.db.values import Confidence, Status
from eval.labels import ProfileLabels


class SystemSkill(BaseModel):
    """One skill a system gave for a profile."""

    skill_id: str
    status: Status
    confidence: Confidence
    inferred_only: bool = False


class Score(BaseModel):
    tp: int
    fp: int
    fn: int
    status_matches: int
    confidence_matches: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def status_accuracy(self) -> float | None:
        return self.status_matches / self.tp if self.tp else None

    @property
    def confidence_accuracy(self) -> float | None:
        return self.confidence_matches / self.tp if self.tp else None

    def summary(self) -> dict[str, float | int | None]:
        return {
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "status_accuracy": self.status_accuracy,
            "confidence_accuracy": self.confidence_accuracy,
        }


class ProfileScore(Score):
    profile_id: str
    found: list[str]
    wrong: list[str]
    missed: list[str]
    ignored: list[str]
    wrong_status: list[str]
    """Found skills whose status differs from the label: `skill: system → label`."""


def score_profile(labels: ProfileLabels, output: list[SystemSkill]) -> ProfileScore:
    expected = {s.skill_id: s for s in labels.skills}
    scored = {s.skill_id: s for s in output if not s.inferred_only}
    found = sorted(set(scored) & set(expected))
    wrong_status = [
        f"{i}: {scored[i].status} → {expected[i].status}"
        for i in found
        if scored[i].status != expected[i].status
    ]
    return ProfileScore(
        profile_id=labels.profile_id,
        tp=len(found),
        fp=len(set(scored) - set(expected)),
        fn=len(set(expected) - set(scored)),
        status_matches=sum(scored[i].status == expected[i].status for i in found),
        confidence_matches=sum(scored[i].confidence == expected[i].confidence for i in found),
        found=found,
        wrong=sorted(set(scored) - set(expected)),
        missed=sorted(set(expected) - set(scored)),
        ignored=sorted(s.skill_id for s in output if s.inferred_only),
        wrong_status=wrong_status,
    )


def total(scores: list[ProfileScore]) -> Score:
    return Score(
        tp=sum(s.tp for s in scores),
        fp=sum(s.fp for s in scores),
        fn=sum(s.fn for s in scores),
        status_matches=sum(s.status_matches for s in scores),
        confidence_matches=sum(s.confidence_matches for s in scores),
    )
