"""A certificate's link to the typed education or experience entry it backs (M12.2,
D-033): `sources.education_id` and `sources.linked_experience_id`, only on certificates,
at most one. Deleting the entry keeps the certificate, unlinked (SET NULL).

Revision ID: f2b4d6e8a0c1
Revises: e1a3c5d7f9b2
Create Date: 2026-12-13

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2b4d6e8a0c1"
down_revision: str | Sequence[str] | None = "e1a3c5d7f9b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("sources", sa.Column("education_id", sa.Uuid(), nullable=True))
    op.add_column("sources", sa.Column("linked_experience_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_sources_education_id_education"),
        "sources",
        "education",
        ["education_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_sources_linked_experience_id_experience"),
        "sources",
        "experience",
        ["linked_experience_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        op.f("ck_sources_entry_links_only_on_certificates"),
        "sources",
        "kind = 'certificate' OR (education_id IS NULL AND linked_experience_id IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_sources_one_entry_link"),
        "sources",
        "education_id IS NULL OR linked_experience_id IS NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_sources_one_entry_link"), "sources", type_="check")
    op.drop_constraint(
        op.f("ck_sources_entry_links_only_on_certificates"), "sources", type_="check"
    )
    op.drop_constraint(
        op.f("fk_sources_linked_experience_id_experience"), "sources", type_="foreignkey"
    )
    op.drop_constraint(op.f("fk_sources_education_id_education"), "sources", type_="foreignkey")
    op.drop_column("sources", "linked_experience_id")
    op.drop_column("sources", "education_id")
