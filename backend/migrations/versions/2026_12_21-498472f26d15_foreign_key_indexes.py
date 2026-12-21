"""Indexes on 11 foreign-key columns that had none (audit fix, 2026-12). Without them,
deleting a user, an agent run, a skill or a contact request made PostgreSQL scan the whole
referencing table to set or cascade the key. `user_skill_evidence`'s two composite keys
were already covered (its primary key and the `evidence_id` index).

Revision ID: 498472f26d15
Revises: 579e6c686cec
Create Date: 2026-12-21 10:27:55.289883

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "498472f26d15"
down_revision: str | Sequence[str] | None = "579e6c686cec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        op.f("ix_activation_codes_created_by"), "activation_codes", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_audit_log_target_user_id"), "audit_log", ["target_user_id"], unique=False
    )
    op.create_index(
        op.f("ix_contact_requests_opportunity_id"),
        "contact_requests",
        ["opportunity_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_contact_requests_sender_id"), "contact_requests", ["sender_id"], unique=False
    )
    op.create_index(op.f("ix_matches_agent_run_id"), "matches", ["agent_run_id"], unique=False)
    op.create_index(
        op.f("ix_notifications_contact_request_id"),
        "notifications",
        ["contact_request_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_submitted_by"), "opportunities", ["submitted_by"], unique=False
    )
    op.create_index(
        op.f("ix_profile_changes_skill_id"), "profile_changes", ["skill_id"], unique=False
    )
    op.create_index(op.f("ix_sources_education_id"), "sources", ["education_id"], unique=False)
    op.create_index(
        op.f("ix_sources_linked_experience_id"), "sources", ["linked_experience_id"], unique=False
    )
    op.create_index(
        op.f("ix_user_skills_agent_run_id"), "user_skills", ["agent_run_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_user_skills_agent_run_id"), table_name="user_skills")
    op.drop_index(op.f("ix_sources_linked_experience_id"), table_name="sources")
    op.drop_index(op.f("ix_sources_education_id"), table_name="sources")
    op.drop_index(op.f("ix_profile_changes_skill_id"), table_name="profile_changes")
    op.drop_index(op.f("ix_opportunities_submitted_by"), table_name="opportunities")
    op.drop_index(op.f("ix_notifications_contact_request_id"), table_name="notifications")
    op.drop_index(op.f("ix_matches_agent_run_id"), table_name="matches")
    op.drop_index(op.f("ix_contact_requests_sender_id"), table_name="contact_requests")
    op.drop_index(op.f("ix_contact_requests_opportunity_id"), table_name="contact_requests")
    op.drop_index(op.f("ix_audit_log_target_user_id"), table_name="audit_log")
    op.drop_index(op.f("ix_activation_codes_created_by"), table_name="activation_codes")
