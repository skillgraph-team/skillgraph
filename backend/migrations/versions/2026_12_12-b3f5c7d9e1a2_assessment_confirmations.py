"""A person confirms a skill (M11.12, D-040): source kind `confirmation`, the
student's consent to show their self-test attempts (`profiles.attempts_consent_at`), and
the audit actions `skill_confirmed` and `attempts_viewed`. CHECK lists by hand.

Revision ID: b3f5c7d9e1a2
Revises: 9a4d6b1c3e27
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3f5c7d9e1a2"
down_revision: str | Sequence[str] | None = "9a4d6b1c3e27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "'cv', 'github_repo', 'certificate', 'manual_project', 'manual_experience', 'self_test'"
ACTIONS = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed', "
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected', 'candidates_searched', 'profile_listed', 'profile_viewed', "
    "'cohort_created', 'cohort_closed', 'cohort_viewed'"
)
NEW_ACTIONS = "'skill_confirmed', 'attempts_viewed'"


def _checks(kinds: str, actions: str) -> None:
    op.drop_constraint(op.f("ck_sources_kind"), "sources", type_="check")
    op.create_check_constraint(op.f("ck_sources_kind"), "sources", f"kind IN ({kinds})")
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({actions})")


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "profiles", sa.Column("attempts_consent_at", sa.DateTime(timezone=True), nullable=True)
    )
    _checks(f"{KINDS}, 'confirmation'", f"{ACTIONS}, {NEW_ACTIONS}")


def downgrade() -> None:
    """Downgrade schema. Confirmations (and their evidence) and the new audit entries are
    deleted first: the old lists refuse them."""
    op.execute(
        "DELETE FROM evidence WHERE source_id IN "
        "(SELECT id FROM sources WHERE kind = 'confirmation')"
    )
    op.execute("DELETE FROM sources WHERE kind = 'confirmation'")
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW_ACTIONS})")
    _checks(KINDS, ACTIONS)
    op.drop_column("profiles", "attempts_consent_at")
