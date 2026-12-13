"""Weekly re-sync switch (M12.6, D-044): `profiles.resync_enabled`, on by default.

Revision ID: e1a3c5d7f9b2
Revises: d9f1b3c5e7a0
Create Date: 2026-12-13

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1a3c5d7f9b2"
down_revision: str | Sequence[str] | None = "d9f1b3c5e7a0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "profiles",
        sa.Column("resync_enabled", sa.Boolean(), server_default="true", nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("profiles", "resync_enabled")
