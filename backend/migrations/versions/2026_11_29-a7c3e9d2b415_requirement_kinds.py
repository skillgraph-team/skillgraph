"""Posting requirements (M7.2): what each one is about, and which system found it.

- `opportunity_requirements.kind`: `skill`, `experience` or `qualification` (default
  `skill`, what every row was before).
- `opportunity_requirements.min_years`: the years of experience asked for, when the
  posting gives a number (experience rows only).
- `opportunity_requirements.produced_by`: `rules` (System A) or `multi_agent` (the
  Opportunity Agent); default `rules`.

Revision ID: a7c3e9d2b415
Revises: f1a2b3c4d5e6
Create Date: 2026-11-29 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7c3e9d2b415"
down_revision: str | Sequence[str] | None = "f1a2b3c4d5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "opportunity_requirements"


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        TABLE, sa.Column("kind", sa.String(length=20), server_default="skill", nullable=False)
    )
    op.add_column(TABLE, sa.Column("min_years", sa.Float(), nullable=True))
    op.add_column(
        TABLE,
        sa.Column("produced_by", sa.String(length=20), server_default="rules", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_opportunity_requirements_kind"),
        TABLE,
        "kind IN ('skill', 'experience', 'qualification')",
    )
    op.create_check_constraint(
        op.f("ck_opportunity_requirements_produced_by"),
        TABLE,
        "produced_by IN ('rules', 'single_agent', 'multi_agent')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_opportunity_requirements_produced_by"), TABLE, type_="check")
    op.drop_constraint(op.f("ck_opportunity_requirements_kind"), TABLE, type_="check")
    op.drop_column(TABLE, "produced_by")
    op.drop_column(TABLE, "min_years")
    op.drop_column(TABLE, "kind")
