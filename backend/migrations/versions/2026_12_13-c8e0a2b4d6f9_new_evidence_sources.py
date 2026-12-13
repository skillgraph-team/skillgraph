"""New evidence sources (M12.1, D-043): source kinds `portfolio` and `linkedin_pdf`, and
the evidence type `portfolio_project`. CHECK lists by hand (autogenerate misses them).
Certificate, portfolio and LinkedIn details go in `sources.details` (JSON): no new column.

Revision ID: c8e0a2b4d6f9
Revises: a7d9f1b3c5e8
Create Date: 2026-12-13

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c8e0a2b4d6f9"
down_revision: str | Sequence[str] | None = "a7d9f1b3c5e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = (
    "'cv', 'github_repo', 'certificate', 'manual_project', 'manual_experience', "
    "'self_test', 'confirmation'"
)
NEW_KINDS = "'portfolio', 'linkedin_pdf'"
TYPES = (
    "'cv_skills_list', 'cv_summary', 'cv_experience', 'cv_project', 'cv_education', "
    "'certificate', 'repo_language', 'repo_dependency', 'repo_code', 'repo_readme', "
    "'manual_project', 'user_added', 'self_test', 'assessment'"
)
NEW_TYPE = "'portfolio_project'"


def _checks(kinds: str, types: str) -> None:
    op.drop_constraint(op.f("ck_sources_kind"), "sources", type_="check")
    op.create_check_constraint(op.f("ck_sources_kind"), "sources", f"kind IN ({kinds})")
    op.drop_constraint(op.f("ck_evidence_type"), "evidence", type_="check")
    op.create_check_constraint(op.f("ck_evidence_type"), "evidence", f"type IN ({types})")


def upgrade() -> None:
    """Upgrade schema."""
    _checks(f"{KINDS}, {NEW_KINDS}", f"{TYPES}, {NEW_TYPE}")


def downgrade() -> None:
    """Downgrade schema. Evidence of the new type and sources of the new kinds (with their
    evidence) are deleted first: the old lists refuse them."""
    op.execute(f"DELETE FROM evidence WHERE type = {NEW_TYPE}")
    op.execute(
        "DELETE FROM evidence WHERE source_id IN "
        f"(SELECT id FROM sources WHERE kind IN ({NEW_KINDS}))"
    )
    op.execute(f"DELETE FROM sources WHERE kind IN ({NEW_KINDS})")
    _checks(KINDS, TYPES)
