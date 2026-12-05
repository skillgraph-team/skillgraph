"""Self-test results as evidence (M11.8, D-040): source kind `self_test` and evidence type
`self_test`. Autogenerate doesn't see CHECK lists, so both are written by hand.

Revision ID: f5bbc8d15a21
Revises: ef96bf7f60a1
Create Date: 2026-12-06

"""

from collections.abc import Sequence

from alembic import op

revision: str = "f5bbc8d15a21"
down_revision: str | Sequence[str] | None = "ef96bf7f60a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "'cv', 'github_repo', 'certificate', 'manual_project', 'manual_experience'"
TYPES = (
    "'cv_skills_list', 'cv_summary', 'cv_experience', 'cv_project', 'cv_education', "
    "'certificate', 'repo_language', 'repo_dependency', 'repo_code', 'repo_readme', "
    "'manual_project', 'user_added'"
)


def _checks(kinds: str, types: str) -> None:
    op.drop_constraint(op.f("ck_sources_kind"), "sources", type_="check")
    op.create_check_constraint(op.f("ck_sources_kind"), "sources", f"kind IN ({kinds})")
    op.drop_constraint(op.f("ck_evidence_type"), "evidence", type_="check")
    op.create_check_constraint(op.f("ck_evidence_type"), "evidence", f"type IN ({types})")


def upgrade() -> None:
    """Upgrade schema."""
    _checks(f"{KINDS}, 'self_test'", f"{TYPES}, 'self_test', 'assessment'")


def downgrade() -> None:
    """Downgrade schema. Self-test sources (and their evidence) are deleted first: the old
    lists don't allow them."""
    op.execute("DELETE FROM sources WHERE kind = 'self_test'")
    op.execute("DELETE FROM evidence WHERE type = 'self_test'")
    _checks(KINDS, f"{TYPES}, 'assessment'")
