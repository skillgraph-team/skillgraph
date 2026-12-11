"""Candidate search (M14.3): the audit log also records searches, candidates listed in
results and candidate cards opened. Autogenerate doesn't see CHECK lists, so the list is
written by hand.

Revision ID: 5d7a9e3f4c21
Revises: 8b4f2c6e1d93
Create Date: 2026-12-11

"""

from collections.abc import Sequence

from alembic import op

revision: str = "5d7a9e3f4c21"
down_revision: str | Sequence[str] | None = "8b4f2c6e1d93"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed', "
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected'"
)
NEW = "'candidates_searched', 'profile_listed', 'profile_viewed'"


def _actions(allowed: str) -> None:
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({allowed})")


def upgrade() -> None:
    """Upgrade schema."""
    _actions(f"{BEFORE}, {NEW}")


def downgrade() -> None:
    """Downgrade schema. The new entries are deleted first: the old list doesn't allow them."""
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW})")
    _actions(BEFORE)
