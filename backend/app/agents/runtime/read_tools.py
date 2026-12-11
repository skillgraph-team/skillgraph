"""The read-only tools agents can call (M5.2): get profile, get evidence, get opportunity.

    tools = build_read_tools(read_only_session, user_id)
    agent = AgentDefinition(name="evidence", ..., tools=tools_for("evidence", tools))

Each tool is built for **one user**: the user id is fixed here, not an argument, so an
agent can't ask for someone else's data. They read through a `ReadOnlySession`, so they
can't write. Outputs are pydantic models whose ids are marked (`SkillRef`, ...), which is
how the loop knows which ids the agent was given (`refs.py`). Quotes and posting text are
returned exactly as written; the loop wraps them in data blocks (`data_blocks.py`).
"""

import uuid
from datetime import date

from pydantic import BaseModel
from sqlalchemy import select

from app.agents.runtime.definition import Tool
from app.agents.runtime.read_only import ReadOnlySession
from app.agents.runtime.refs import EvidenceRef, OpportunityRef, SkillRef
from app.db.models import (
    Education,
    Experience,
    Opportunity,
    OpportunityRequirement,
    Profile,
    User,
)
from app.db.values import (
    Confidence,
    EvidenceType,
    Importance,
    Judgement,
    OpportunityKind,
    SourceLanguage,
    Status,
)
from app.opportunities.visibility import is_visible
from app.services.skill_profile import list_skills

# --- get_profile -----------------------------------------------------------------------


class ProfileQuery(BaseModel):
    pass


class EducationItem(BaseModel):
    institution: str
    degree: str | None
    field_of_study: str | None
    start_date: date | None
    end_date: date | None
    description: str | None


class ExperienceItem(BaseModel):
    organization: str
    role: str | None
    start_date: date | None
    end_date: date | None
    description: str | None


class ProfileSkill(BaseModel):
    skill_id: SkillRef
    status: Status
    confidence: Confidence
    hidden: bool
    """The user hid it from their profile."""
    disputed: bool
    """The user says it's wrong."""


class ProfileView(BaseModel):
    headline: str | None
    education: list[EducationItem]
    experience: list[ExperienceItem]
    skills: list[ProfileSkill]


# --- get_evidence ----------------------------------------------------------------------


class EvidenceQuery(BaseModel):
    skill_id: str | None = None
    """Only this skill's evidence; empty for all of it."""


class EvidenceItem(BaseModel):
    skill_id: SkillRef
    evidence_id: EvidenceRef
    type: EvidenceType
    quote: str
    language: SourceLanguage
    judgement: Judgement
    reason_code: str


class EvidenceList(BaseModel):
    items: list[EvidenceItem]


# --- get_opportunity -------------------------------------------------------------------


class OpportunityQuery(BaseModel):
    opportunity_id: uuid.UUID


class RequirementItem(BaseModel):
    skill_id: SkillRef | None
    """None until the posting's words are matched to the skill list."""
    raw_text: str
    importance: Importance


class OpportunityView(BaseModel):
    opportunity_id: OpportunityRef
    title: str
    organization: str
    kind: OpportunityKind
    location: str | None
    description: str
    language: SourceLanguage
    requirements: list[RequirementItem]


# --- the tools -------------------------------------------------------------------------


def build_read_tools(session: ReadOnlySession, user_id: uuid.UUID) -> tuple[Tool, ...]:  # type: ignore[type-arg]
    def get_profile(_: ProfileQuery) -> ProfileView:
        profile = session.scalar(select(Profile).where(Profile.user_id == user_id))
        education = _rows(session, Education, profile)
        experience = _rows(session, Experience, profile)
        return ProfileView(
            headline=profile.headline if profile else None,
            education=[EducationItem.model_validate(e, from_attributes=True) for e in education],
            experience=[ExperienceItem.model_validate(e, from_attributes=True) for e in experience],
            skills=[
                ProfileSkill(
                    skill_id=s.skill_id,
                    status=s.status,
                    confidence=s.confidence,
                    hidden=s.hidden,
                    disputed=s.disputed,
                )
                for s in list_skills(session, _user(session, user_id))
            ],
        )

    def get_evidence(query: EvidenceQuery) -> EvidenceList:
        skills = list_skills(session, _user(session, user_id))
        return EvidenceList(
            items=[
                EvidenceItem(
                    skill_id=s.skill_id,
                    evidence_id=str(e.id),
                    type=e.type,
                    quote=e.quote,
                    language=e.language,
                    judgement=e.judgement,
                    reason_code=e.reason_code,
                )
                for s in skills
                if query.skill_id is None or s.skill_id == query.skill_id
                for e in s.evidence
            ]
        )

    def get_opportunity(query: OpportunityQuery) -> OpportunityView:
        posting = session.get(Opportunity, query.opportunity_id)
        if posting is None or not is_visible(posting):
            raise LookupError(f"no opportunity {query.opportunity_id}")
        requirements = session.scalars(
            select(OpportunityRequirement)
            .where(OpportunityRequirement.opportunity_id == posting.id)
            .order_by(OpportunityRequirement.raw_text)
        )
        return OpportunityView(
            opportunity_id=str(posting.id),
            title=posting.title,
            organization=posting.organization,
            kind=posting.kind,
            location=posting.location,
            description=posting.description,
            language=posting.language,
            requirements=[
                RequirementItem.model_validate(r, from_attributes=True) for r in requirements
            ],
        )

    return (
        Tool(
            name="get_profile",
            description="The user's headline, education, experience and current skills.",
            input_model=ProfileQuery,
            run=get_profile,
        ),
        Tool(
            name="get_evidence",
            description="The evidence quotes behind the user's skills, with their judgement. "
            "Give skill_id for one skill, or leave it out for all.",
            input_model=EvidenceQuery,
            run=get_evidence,
        ),
        Tool(
            name="get_opportunity",
            description="One job or internship posting and the skills it asks for.",
            input_model=OpportunityQuery,
            run=get_opportunity,
        ),
    )


def _user(session: ReadOnlySession, user_id: uuid.UUID) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise LookupError(f"no user {user_id}")
    return user


def _rows[M: (Education, Experience)](
    session: ReadOnlySession, model: type[M], profile: Profile | None
) -> list[M]:
    if profile is None:
        return []
    return list(
        session.scalars(
            select(model).where(model.profile_id == profile.id).order_by(model.position)
        )
    )
