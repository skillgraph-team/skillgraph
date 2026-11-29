"""Agent-built profiles (M6.4): a run's result, and the agent's explanation per link.

- `agent_runs.result` (JSON): what a run produced, e.g. "build_profile"'s changes since
  the last build. Empty while it runs and for runs that produce nothing to keep.
- `user_skill_evidence.explanation`: the Evidence Agent's one sentence for this link, in
  the run's language (shown in M6.5). Empty for links the rules judged.

Revision ID: f1a2b3c4d5e6
Revises: e4b7c2d9f810
Create Date: 2026-11-29 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f1a2b3c4d5e6"
down_revision: str | Sequence[str] | None = "e4b7c2d9f810"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "agent_runs", sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column("user_skill_evidence", sa.Column("explanation", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("user_skill_evidence", "explanation")
    op.drop_column("agent_runs", "result")
