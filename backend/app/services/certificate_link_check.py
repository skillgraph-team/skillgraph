"""Checking an uploaded certificate's credential link (M12.3, D-043, D-045).

`check_certificate_link(session, user, source_id, fetcher)`:
1. load the user's certificate source (`CertificateNotFoundError` otherwise);
2. compare the issuer's page with the profile's display name and the certificate's title
   (app/ingestion/credential_pages.py);
3. store the outcome on the source: `details.link_status` (`checked` / `mismatch` /
   `unchecked`, or `none` when the certificate has neither link nor id) and
   `details.link_check` = `{"reason", "issuer", "checked_at"}`;
The skills change on the next profile build (`POST /skills/build`), as after an upload:
the certificate finder copies `link_status` into each evidence location and the judge turns
it into `certificate_link_checked` or `certificate_link_mismatch`.

The check is a fact set here, never by an agent (D-043), and it never makes a skill
`assessed`: a certificate stays a claim. Flushes but never commits.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Source, User
from app.ingestion.credential_pages import CheckResult, check_credential
from app.ingestion.safe_fetch import SafeFetcher
from app.services.certificate_uploads import CertificateNotFoundError
from app.services.profiles import get_or_create_profile


def check_certificate_link(
    session: Session, user: User, source_id: uuid.UUID, *, fetcher: SafeFetcher
) -> Source:
    source = session.scalar(
        select(Source).where(
            Source.id == source_id, Source.user_id == user.id, Source.kind == "certificate"
        )
    )
    if source is None:
        raise CertificateNotFoundError
    details = dict(source.details or {})
    result = check_credential(
        details.get("credential_url"),
        holder=get_or_create_profile(session, user).display_name,
        title=details.get("title") or source.title,
        fetcher=fetcher,
    )
    status = _status(result, has_id=details.get("credential_id") is not None)
    source.details = details | {
        "link_status": status,
        "link_check": {
            "reason": result.reason,
            "issuer": result.issuer,
            "checked_at": datetime.now(UTC).isoformat(),
        },
    }
    session.flush()
    return source


def _status(result: CheckResult, *, has_id: bool) -> str:
    if result.reason == "no_link" and not has_id:
        return "none"
    return result.status
