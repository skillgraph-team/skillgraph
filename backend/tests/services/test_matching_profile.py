"""What the Matching and Evidence Agents get to see of a profile (`profile_for_matching`).
Needs the test database.

Evidence no agent may re-judge is left out: self-tests and confirmations (D-040), and a
certificate whose credential link was checked or didn't match (D-043). A certificate
nobody could check is still sent. (Audit fix: checked certificates used to be sent.)
"""

from sqlalchemy.orm import Session

from app.services.matches import profile_for_matching
from tests.db.factories import (
    make_evidence,
    make_link,
    make_skill,
    make_source,
    make_user,
    make_user_skill,
)


def test_rules_only_evidence_is_left_out(db_session: Session) -> None:
    user = make_user(db_session)
    skill = make_skill(db_session)
    row = make_user_skill(db_session, user, skill)
    kept = []
    for kind, link_status, sent in [
        ("certificate", "checked", False),
        ("certificate", "mismatch", False),
        ("certificate", "unchecked", True),
        ("self_test", None, False),
        ("cv_skills_list", None, True),
    ]:
        location = {"link_status": link_status} if link_status else {}
        source = make_source(
            db_session, user, kind="certificate" if kind == "certificate" else "cv"
        )
        evidence = make_evidence(db_session, user, source, type=kind, location=location)
        make_link(db_session, row, evidence)
        if sent:
            kept.append(str(evidence.id))

    [matched] = profile_for_matching(db_session, user)
    assert sorted(e.evidence_id for e in matched.evidence) == sorted(kept)
