"""The skills the rules find in a CV or LinkedIn export (M4.2): runs the CV finder
(app/skills/cv_finder.py) on the source's stored text. Nothing is saved here.
"""

from app.db.models import Source
from app.db.values import CV_KINDS
from app.skills.cv_finder import find_in_cv
from app.skills.findings import Finding
from app.skills.index import SkillIndex


class NotACvError(Exception):
    """The source isn't a CV: a mistake in the calling code, not a user error, so it has
    no API error code."""


def cv_findings(source: Source, index: SkillIndex) -> list[Finding]:
    if source.kind not in CV_KINDS:
        raise NotACvError
    return find_in_cv(source.text or "", index, cv_language=source.language)
