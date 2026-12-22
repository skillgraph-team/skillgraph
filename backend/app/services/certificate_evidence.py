"""The skills the rules find in an uploaded certificate (M12.2): runs the certificate
finder on its title and text, with its credential link status (D-043). Nothing is saved here.
"""

from app.db.models import Source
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
