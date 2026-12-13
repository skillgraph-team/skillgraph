"""Evidence from an uploaded certificate (M12.2): run the certificate finder on the
certificate's title and text, with its credential link status (D-043), and replace that
source's evidence. Flushes but never commits.
"""

from sqlalchemy.orm import Session

from app.db.models import Source
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.skills.certificate_finder import find_in_certificate
from app.skills.findings import Finding
from app.skills.index import SkillIndex


def certificate_findings(source: Source, index: SkillIndex) -> list[Finding]:
    details = source.details or {}
    return find_in_certificate(
        details.get("title") or source.title,
        source.text or "",
        index,
        link_status=details.get("link_status", "none"),
    )


def save_certificate_evidence(
    session: Session, source: Source, index: SkillIndex
) -> list[FoundEvidence]:
    return replace_source_evidence(session, source, certificate_findings(source, index))
