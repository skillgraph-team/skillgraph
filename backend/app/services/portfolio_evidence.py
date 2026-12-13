"""Evidence from a portfolio website (M12.4, D-043): run the portfolio finder on the
pages saved on a `portfolio` source and replace that source's evidence. The pages are
read from `source.details["pages"]`, so building a profile never fetches the site again.
Flushes but never commits.
"""

from sqlalchemy.orm import Session

from app.db.models import Source
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.portfolio_finder import find_in_portfolio


def portfolio_findings(source: Source, index: SkillIndex) -> list[Finding]:
    return find_in_portfolio((source.details or {}).get("pages", []), index)


def save_portfolio_evidence(
    session: Session, source: Source, index: SkillIndex
) -> list[FoundEvidence]:
    return replace_source_evidence(session, source, portfolio_findings(source, index))
