"""Institution cohorts and student links (M15.2, D-026): `cohorts` (invite codes) and
`institution_links` (a student in a cohort, with consent), and the cohort actions in the
audit log. CHECK lists are written by hand.

Revision ID: 7e2c4a8b9f15
Revises: 5d7a9e3f4c21
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7e2c4a8b9f15"
down_revision: str | Sequence[str] | None = "5d7a9e3f4c21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = (
    "'organization_created', 'organization_renamed', 'organization_verified', "
    "'organization_unverified', 'member_added', 'member_removed', 'member_role_changed', "
    "'posting_submitted', 'posting_edited', 'posting_withdrawn', 'posting_approved', "
    "'posting_rejected', 'candidates_searched', 'profile_listed', 'profile_viewed'"
)
NEW = "'cohort_created', 'cohort_closed'"


def _actions(allowed: str) -> None:
    op.drop_constraint(op.f("ck_audit_log_action"), "audit_log", type_="check")
    op.create_check_constraint(op.f("ck_audit_log_action"), "audit_log", f"action IN ({allowed})")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "cohorts",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name=op.f("fk_cohorts_organization_id_organizations"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cohorts")),
        sa.UniqueConstraint("code", name=op.f("uq_cohorts_code")),
    )  # fmt: skip
    op.create_index(op.f("ix_cohorts_organization_id"), "cohorts", ["organization_id"])
    op.create_table(
        "institution_links",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("cohort_id", sa.Uuid(), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["cohort_id"], ["cohorts.id"],
            name=op.f("fk_institution_links_cohort_id_cohorts"), ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name=op.f("fk_institution_links_user_id_users"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_institution_links")),
        sa.UniqueConstraint(
            "user_id", "cohort_id", name=op.f("uq_institution_links_user_id_cohort_id")
        ),
    )  # fmt: skip
    op.create_index(op.f("ix_institution_links_cohort_id"), "institution_links", ["cohort_id"])
    op.create_index(op.f("ix_institution_links_user_id"), "institution_links", ["user_id"])
    _actions(f"{BEFORE}, {NEW}")


def downgrade() -> None:
    """Downgrade schema. Cohort audit entries are deleted first: the old list refuses them."""
    op.execute(f"DELETE FROM audit_log WHERE action IN ({NEW})")
    _actions(BEFORE)
    op.drop_index(op.f("ix_institution_links_user_id"), table_name="institution_links")
    op.drop_index(op.f("ix_institution_links_cohort_id"), table_name="institution_links")
    op.drop_table("institution_links")
    op.drop_index(op.f("ix_cohorts_organization_id"), table_name="cohorts")
    op.drop_table("cohorts")
