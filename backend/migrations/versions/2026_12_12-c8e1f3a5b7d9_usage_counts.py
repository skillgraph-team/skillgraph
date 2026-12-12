"""Usage numbers without tracking people (M16.8): `usage_counts`, one row per day and
event with a count, and nothing that could name a person.

Revision ID: c8e1f3a5b7d9
Revises: b3f5c7d9e1a2
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c8e1f3a5b7d9"
down_revision: str | Sequence[str] | None = "b3f5c7d9e1a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "usage_counts",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("event", sa.String(length=30), nullable=False),
        sa.Column("count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "event IN ('signed_up', 'source_added', 'profile_built', 'match_opened', "
            "'assessment_finished')",
            name=op.f("ck_usage_counts_event"),
        ),
        sa.PrimaryKeyConstraint("day", "event", name=op.f("pk_usage_counts")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("usage_counts")
