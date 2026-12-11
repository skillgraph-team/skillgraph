"""Student visibility settings (M14.2, D-025): `sharing_level` (default `hidden`) and
`sharing_consent_at` on `profiles`. Every existing student starts hidden.

Revision ID: 8b4f2c6e1d93
Revises: 3c1e5a9d2b70
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8b4f2c6e1d93"
down_revision: str | Sequence[str] | None = "3c1e5a9d2b70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "profiles",
        sa.Column("sharing_level", sa.String(length=30), server_default="hidden", nullable=False),
    )
    op.add_column(
        "profiles", sa.Column("sharing_consent_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_profiles_sharing_level"),
        "profiles",
        "sharing_level IN ('hidden', 'skills', 'skills_with_evidence')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_profiles_sharing_level"), "profiles", type_="check")
    op.drop_column("profiles", "sharing_consent_at")
    op.drop_column("profiles", "sharing_level")
