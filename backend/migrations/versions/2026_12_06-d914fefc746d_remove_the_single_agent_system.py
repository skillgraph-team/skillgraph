"""Remove the single-agent system (D-041): `single_agent` leaves the list of systems.

Rows it produced are deleted first: its matches, its runs (their messages go with them,
ON DELETE CASCADE) and its posting requirements; user skills it built (none: it never
built profiles) too, for safety. The CHECK lists are written by hand.

Revision ID: d914fefc746d
Revises: ec3d51497ba3
Create Date: 2026-12-06

"""

from collections.abc import Sequence

from alembic import op

revision: str = "d914fefc746d"
down_revision: str | Sequence[str] | None = "ec3d51497ba3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECKS = [
    ("agent_runs", "system"),
    ("matches", "produced_by"),
    ("opportunity_requirements", "produced_by"),
    ("user_skills", "produced_by"),
]


def _set(values: str) -> None:
    for table, column in CHECKS:
        name = op.f(f"ck_{table}_{column}")
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, f"{column} IN ({values})")


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("DELETE FROM matches WHERE produced_by = 'single_agent'")
    op.execute("DELETE FROM user_skills WHERE produced_by = 'single_agent'")
    op.execute("DELETE FROM opportunity_requirements WHERE produced_by = 'single_agent'")
    op.execute("DELETE FROM agent_runs WHERE system = 'single_agent'")
    _set("'rules', 'multi_agent'")


def downgrade() -> None:
    """Downgrade schema: the value is allowed again (the deleted rows don't come back)."""
    _set("'rules', 'single_agent', 'multi_agent'")
