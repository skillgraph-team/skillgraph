"""Cohort analytics (M15.3): the audit log also records institutions viewing figures
(`cohort_viewed`). The CHECK list is written by hand.

Revision ID: 9a4d6b1c3e27
Revises: 7e2c4a8b9f15
Create Date: 2026-12-12

"""

from collections.abc import Sequence

from alembic import op

revision: str = "9a4d6b1c3e27"
down_revision: str | Sequence[str] | None = "7e2c4a8b9f15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed', "
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected', 'candidates_searched', 'profile_listed', 'profile_viewed', "
    "'cohort_created', 'cohort_closed'"
)
NEW = "'cohort_viewed'"


def _actions(allowed: str) -> None:
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({allowed})")


def upgrade() -> None:
    """Upgrade schema."""
    _actions(f"{BEFORE}, {NEW}")


def downgrade() -> None:
    """Downgrade schema. The new entries are deleted first: the old list refuses them."""
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW})")
    _actions(BEFORE)
