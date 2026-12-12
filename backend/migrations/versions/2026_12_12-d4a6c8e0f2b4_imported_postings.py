"""Imported postings (M13.4, D-022): `source` and `external_id` on `opportunities`, unique
together, so importing again updates a posting instead of adding a copy.

Revision ID: d4a6c8e0f2b4
Revises: c8e1f3a5b7d9
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4a6c8e0f2b4"
down_revision: str | Sequence[str] | None = "c8e1f3a5b7d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("opportunities", sa.Column("source", sa.String(length=30), nullable=True))
    op.add_column("opportunities", sa.Column("external_id", sa.String(length=200), nullable=True))
    op.create_unique_constraint(
        op.f("uq_opportunities_source_external_id"), "opportunities", ["source", "external_id"]
    )


def downgrade() -> None:
    """Downgrade schema. Imported postings are deleted first: nothing would tell them apart."""
    op.execute("DELETE FROM opportunities WHERE source IS NOT NULL")
    op.drop_constraint(op.f("uq_opportunities_source_external_id"), "opportunities", type_="unique")
    op.drop_column("opportunities", "external_id")
    op.drop_column("opportunities", "source")
