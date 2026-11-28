"""At most one running agent run per user (M5.7, D-035): a partial unique index.

Two requests at the same moment can't both start a run: the second insert fails.
Evaluation runs (no user) aren't limited.

Revision ID: e4b7c2d9f810
Revises: d8e2f4a61b37
Create Date: 2026-11-28 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4b7c2d9f810"
down_revision: str | Sequence[str] | None = "d8e2f4a61b37"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "uq_agent_runs_one_running_per_user",
        "agent_runs",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'running' AND user_id IS NOT NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("uq_agent_runs_one_running_per_user", table_name="agent_runs")
