"""All database models (tables). Import models from here: `from app.db.models import User`.

Every model must be imported below, or Alembic's autogenerate won't see it.
Diagram and notes: docs/design/schema.md.
"""

from app.db.base import Base
from app.db.models.activation_codes import ActivationCode, ActivationRedemption
from app.db.models.agent_runs import AgentMessage, AgentRun
from app.db.models.assessments import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
)
from app.db.models.contacts import ContactRequest
from app.db.models.email_tokens import EmailToken
from app.db.models.institutions import Cohort, InstitutionLink
from app.db.models.notifications import Notification
from app.db.models.opportunities import Match, Opportunity, OpportunityRequirement
from app.db.models.organizations import AuditEntry, Membership, Organization
from app.db.models.profile_changes import ProfileChange
from app.db.models.skills import Skill, SkillAlias, SkillRelation
from app.db.models.sources import Evidence, Source
from app.db.models.usage import UsageCount
from app.db.models.user_skills import UserSkill, UserSkillEvidence
from app.db.models.users import Education, Experience, ManualProject, Profile, User

__all__ = [
    "ActivationCode",
    "ActivationRedemption",
    "ContactRequest",
    "Notification",
    "EmailToken",
    "UsageCount",
    "Cohort",
    "InstitutionLink",
    "AgentMessage",
    "AgentRun",
    "Assessment",
    "AssessmentAnswer",
    "AssessmentAttempt",
    "AssessmentQuestion",
    "AuditEntry",
    "Base",
    "Education",
    "Evidence",
    "Experience",
    "ManualProject",
    "Match",
    "Membership",
    "Opportunity",
    "OpportunityRequirement",
    "Organization",
    "Profile",
    "ProfileChange",
    "Skill",
    "SkillAlias",
    "SkillRelation",
    "Source",
    "User",
    "UserSkill",
    "UserSkillEvidence",
]
