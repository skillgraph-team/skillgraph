"""The evidence a person's confirmation gives (M11.12, D-040): one `assessment` record per
`confirmation` source, made from the source's own details, so a profile
rebuild recreates it. Judged by the rules only (`judge`: `assessment_confirmed`), never by
an agent. Kept apart from app/services/confirmations.py so the profile builds can import
it without importing the organization side.
"""

from sqlalchemy.orm import Session

from app.db.models import Source
from app.services.evidence_records import FoundEvidence, replace_source_evidence
from app.skills.findings import Finding


def confirmation_findings(source: Source) -> list[Finding]:
    """The one evidence record a confirmation gives (judged by the rules: `judge`)."""
    details = source.details
    return [
        Finding(
            type="assessment",
            quote=str(details.get("organization", ""))[:300] or "—",
            location={
                "confirmed": True,
                "passed": True,
                "organization": details.get("organization"),
                "organization_id": details.get("organization_id"),
                "assessment_id": details.get("assessment_id"),
                "confirmed_at": details.get("confirmed_at"),
            },
            language="other",
            skill_ids=[str(details["skill_id"])],
        )
    ]


def save_confirmation_evidence(session: Session, source: Source) -> list[FoundEvidence]:
    return replace_source_evidence(session, source, confirmation_findings(source))
