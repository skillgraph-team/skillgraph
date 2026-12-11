"""Employer postings and moderation (M13.3): status, submitting organization and account,
rejection reason and closing date on `opportunities`, and the posting actions in the audit
log. Existing (curated) postings become `approved`. Autogenerate doesn't see CHECK lists,
so they are written by hand.

Revision ID: 3c1e5a9d2b70
Revises: edb77721a744
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3c1e5a9d2b70"
down_revision: str | Sequence[str] | None = "edb77721a744"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIONS = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed'"
)
POSTING_ACTIONS = (
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected'"
)
STATUSES = "'pending', 'approved', 'rejected', 'withdrawn'"
REASONS = "'spam', 'suspected_scam', 'not_entry_level', 'incomplete', 'duplicate', 'other'"


def _actions(allowed: str) -> None:
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({allowed})")


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "opportunities",
        sa.Column("status", sa.String(length=20), server_default="approved", nullable=False),
    )
    op.add_column("opportunities", sa.Column("organization_id", sa.Uuid(), nullable=True))
    op.add_column("opportunities", sa.Column("submitted_by", sa.Uuid(), nullable=True))
    op.add_column(
        "opportunities", sa.Column("rejection_reason", sa.String(length=30), nullable=True)
    )
    op.add_column("opportunities", sa.Column("closes_on", sa.Date(), nullable=True))
    op.create_index(op.f("ix_opportunities_organization_id"), "opportunities", ["organization_id"])
    op.create_foreign_key(
        op.f("fk_opportunities_organization_id_organizations"),
        "opportunities",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        op.f("fk_opportunities_submitted_by_users"),
        "opportunities",
        "users",
        ["submitted_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        op.f("ck_opportunities_status"), "opportunities", f"status IN ({STATUSES})"
    )
    op.create_check_constraint(
        op.f("ck_opportunities_rejection_reason"),
        "opportunities",
        f"rejection_reason IS NULL OR rejection_reason IN ({REASONS})",
    )
    _actions(f"{ACTIONS}, {POSTING_ACTIONS}")


def downgrade() -> None:
    """Downgrade schema. Submitted postings and posting audit entries are deleted first: the
    old schema has no place for them."""
    op.execute("DELETE FROM opportunities WHERE organization_id IS NOT NULL")
    op.execute(f"DELETE FROM audit_log WHERE action IN ({POSTING_ACTIONS})")
    _actions(ACTIONS)
    op.drop_constraint(op.f("ck_opportunities_rejection_reason"), "opportunities", type_="check")
    op.drop_constraint(op.f("ck_opportunities_status"), "opportunities", type_="check")
    op.drop_constraint(
        op.f("fk_opportunities_submitted_by_users"), "opportunities", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_opportunities_organization_id_organizations"),
        "opportunities",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_opportunities_organization_id"), table_name="opportunities")
    for column in ("closes_on", "rejection_reason", "submitted_by", "organization_id", "status"):
        op.drop_column("opportunities", column)
