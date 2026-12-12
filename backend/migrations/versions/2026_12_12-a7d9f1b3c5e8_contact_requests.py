"""Contact requests (M14.5, D-025): `contact_requests`; notifications get a `kind`
(new_match / contact_request) and a link to the request, `opportunity_id` and `category`
becoming optional; the audit log records `contact_requested`.

Revision ID: a7d9f1b3c5e8
Revises: f6c8e0a2b4d7
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7d9f1b3c5e8"
down_revision: str | Sequence[str] | None = "f6c8e0a2b4d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIONS = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed', "
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected', 'candidates_searched', 'profile_listed', 'profile_viewed', "
    "'cohort_created', 'cohort_closed', 'cohort_viewed', 'skill_confirmed', 'attempts_viewed'"
)


def _actions(allowed: str) -> None:
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({allowed})")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "contact_requests",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("share_github", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'declined', 'withdrawn', 'cancelled')",
            name=op.f("ck_contact_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id"], ["opportunities.id"],
            name=op.f("fk_contact_requests_opportunity_id_opportunities"), ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name=op.f("fk_contact_requests_organization_id_organizations"), ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"], ["users.id"], name=op.f("fk_contact_requests_sender_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["users.id"], name=op.f("fk_contact_requests_student_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contact_requests")),
    )  # fmt: skip
    op.create_index(
        op.f("ix_contact_requests_organization_id"), "contact_requests", ["organization_id"]
    )
    op.create_index(op.f("ix_contact_requests_student_id"), "contact_requests", ["student_id"])
    op.add_column(
        "notifications",
        sa.Column("kind", sa.String(length=20), server_default="new_match", nullable=False),
    )
    op.add_column("notifications", sa.Column("contact_request_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_notifications_contact_request_id_contact_requests"), "notifications",
        "contact_requests", ["contact_request_id"], ["id"], ondelete="CASCADE",
    )  # fmt: skip
    op.create_check_constraint(
        op.f("ck_notifications_kind"), "notifications", "kind IN ('new_match', 'contact_request')"
    )
    op.alter_column("notifications", "opportunity_id", nullable=True)
    op.alter_column("notifications", "category", nullable=True)
    _actions(f"{ACTIONS}, 'contact_requested'")


def downgrade() -> None:
    """Downgrade schema. Contact-request notifications and audit entries go first."""
    op.execute("DELETE FROM notifications WHERE kind <> 'new_match'")
    op.execute("DELETE FROM audit_log WHERE action = 'contact_requested'")
    _actions(ACTIONS)
    op.alter_column("notifications", "category", nullable=False)
    op.alter_column("notifications", "opportunity_id", nullable=False)
    op.drop_constraint(op.f("ck_notifications_kind"), "notifications", type_="check")
    op.drop_constraint(
        op.f("fk_notifications_contact_request_id_contact_requests"), "notifications",
        type_="foreignkey",
    )  # fmt: skip
    op.drop_column("notifications", "contact_request_id")
    op.drop_column("notifications", "kind")
    op.drop_index(op.f("ix_contact_requests_student_id"), table_name="contact_requests")
    op.drop_index(op.f("ix_contact_requests_organization_id"), table_name="contact_requests")
    op.drop_table("contact_requests")
