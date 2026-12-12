"""New-match notifications (M13.10): `notifications`, and the student's preferences on
`profiles` (`match_alerts` on, `weekly_digest` off, `digest_token` for unsubscribing).

Revision ID: f6c8e0a2b4d7
Revises: e5b7d9f1a3c6
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6c8e0a2b4d7"
down_revision: str | Sequence[str] | None = "e5b7d9f1a3c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "profiles", sa.Column("match_alerts", sa.Boolean(), server_default="true", nullable=False)
    )
    op.add_column(
        "profiles",
        sa.Column("weekly_digest", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column("profiles", sa.Column("digest_token", sa.String(length=64), nullable=True))
    op.create_unique_constraint(op.f("uq_profiles_digest_token"), "profiles", ["digest_token"])
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("emailed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id"], ["opportunities.id"],
            name=op.f("fk_notifications_opportunity_id_opportunities"), ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notifications_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
        sa.UniqueConstraint(
            "user_id", "opportunity_id", name=op.f("uq_notifications_user_id_opportunity_id")
        ),
    )  # fmt: skip
    op.create_index(op.f("ix_notifications_opportunity_id"), "notifications", ["opportunity_id"])
    op.create_index(op.f("ix_notifications_user_id"), "notifications", ["user_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_notifications_user_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_opportunity_id"), table_name="notifications")
    op.drop_table("notifications")
    op.drop_constraint(op.f("uq_profiles_digest_token"), "profiles", type_="unique")
    op.drop_column("profiles", "digest_token")
    op.drop_column("profiles", "weekly_digest")
    op.drop_column("profiles", "match_alerts")
