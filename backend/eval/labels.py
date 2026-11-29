"""Loads the correct answers (labels) for the test profiles (M1.6).

One JSON file per profile in eval/data/labels/ (made-up profiles, committed) or
eval/data/private/labels/ (real profiles, never committed, D-013). Each label is one
skill with its correct status and confidence, the judged evidence links they follow
from (docs/design/evidence-model.md sections 3 to 5), and a one-line reason.

Written by Claude Code from the evidence model alone, before any system ran (D-036).
How to label: docs/design/labeling-guide.md. Format: eval/data/labels/README.md.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.db.values import Confidence, EvidenceType, Judgement

LABELS_DIR = Path(__file__).parent / "data" / "labels"
PRIVATE_LABELS_DIR = Path(__file__).parent / "data" / "private" / "labels"


class LabelLink(BaseModel):
    """One judged piece of evidence. `source` is `cv` or `repo:<repo name>`; `where`
    says where it is (CV section and words, or `<Language> <share>%` for a repo
    language)."""

    model_config = ConfigDict(extra="forbid")

    source: str
    type: EvidenceType
    judgement: Judgement
    reason_code: str
    where: str


class SkillLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str
    status: Literal["unverified", "claimed", "demonstrated"]
    confidence: Confidence
    links: list[LabelLink]
    reason: str


class ProfileLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    labeled_by: str
    skills: list[SkillLabel]


def load_labels(folder: Path = LABELS_DIR) -> list[ProfileLabels]:
    """Every profile's labels in `folder`, sorted by profile id."""
    files = sorted(folder.glob("p*.json"))
    return [ProfileLabels.model_validate_json(f.read_text(encoding="utf-8")) for f in files]
