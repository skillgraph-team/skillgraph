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

**Matching (M9.1):** a system ranks a profile's labeled postings (eval/ranking.py).
- **Precision@k**: of the top k, the share labeled relevant (GLOSSARY). A missing place
  (a run that gave fewer than k, or none) counts as not relevant: the division is by k.
- **Strong precision**: of the ranked postings the system calls `strong`, the share
  labeled relevant. `None` when it called none strong.
`ranking_total` adds the hits of several profiles, then divides.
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


class RankingScore(BaseModel):
    """Counts for one or more profiles' rankings."""

    profiles: int
    hits_at_1: int
    hits_at_2: int
    strong: int
    strong_relevant: int

    @property
    def precision_at_1(self) -> float:
        return self.hits_at_1 / self.profiles if self.profiles else 0.0

    @property
    def precision_at_2(self) -> float:
        return self.hits_at_2 / (2 * self.profiles) if self.profiles else 0.0

    @property
    def strong_precision(self) -> float | None:
        return self.strong_relevant / self.strong if self.strong else None

    def summary(self) -> dict[str, float | int | None]:
        return {
            "profiles": self.profiles,
            "hits_at_1": self.hits_at_1,
            "hits_at_2": self.hits_at_2,
            "strong": self.strong,
            "strong_relevant": self.strong_relevant,
            "precision_at_1": self.precision_at_1,
            "precision_at_2": self.precision_at_2,
            "strong_precision": self.strong_precision,
        }


class ProfileRanking(RankingScore):
    profile_id: str
    ranked: list[str]
    """Posting ids, best first."""
    categories: list[str]
    """The system's category for each ranked posting."""


def score_ranking(
    profile_id: str, ranked: list[str], categories: list[str], relevant: dict[str, bool]
) -> ProfileRanking:
    """`relevant`: the profile's labels, by posting id."""
    hits = [relevant[p] for p in ranked]
    strong = [hit for hit, c in zip(hits, categories, strict=True) if c == "strong"]
    return ProfileRanking(
        profile_id=profile_id,
        ranked=ranked,
        categories=categories,
        profiles=1,
        hits_at_1=sum(hits[:1]),
        hits_at_2=sum(hits[:2]),
        strong=len(strong),
        strong_relevant=sum(strong),
    )


def ranking_total(scores: list[ProfileRanking]) -> RankingScore:
    return RankingScore(
        profiles=sum(s.profiles for s in scores),
        hits_at_1=sum(s.hits_at_1 for s in scores),
        hits_at_2=sum(s.hits_at_2 for s in scores),
        strong=sum(s.strong for s in scores),
        strong_relevant=sum(s.strong_relevant for s in scores),
    )
