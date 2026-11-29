"""What a posting asks for, in one shape both extractors return (M7.2): the rules
(`app/skills/posting_finder.py`, System A) and the Opportunity Agent
(`app/agents/opportunity.py`, System C). The service
`app/services/opportunity_requirements.py` saves it as `opportunity_requirements` rows.

- `skills`: skill-list ids, each `required` or `nice_to_have`.
- `experience`: how much experience is asked for. `min_years` is the lowest number of
  years the text accepts ("0 to 2 years" gives 0, "6 months" gives 0.5), or None if it
  gives no number ("a first experience with Spark").
- `qualifications`: a degree, a year of study, a school, a certificate.

`raw_text` is always the posting's own words, copied as written (never translated), so
an explanation can quote it.
"""

from pydantic import BaseModel, Field

from app.agents.runtime.refs import SkillRef
from app.db.values import Importance


class Requirement(BaseModel):
    """What every kind of requirement has."""

    importance: Importance
    raw_text: str


class SkillRequirement(Requirement):
    skill_id: SkillRef


class ExperienceRequirement(Requirement):
    min_years: float | None = Field(default=None, ge=0)


class QualificationRequirement(Requirement):
    pass


class PostingRequirements(BaseModel):
    skills: list[SkillRequirement]
    experience: list[ExperienceRequirement]
    qualifications: list[QualificationRequirement]
