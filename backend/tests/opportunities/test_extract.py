"""Tests for saving posting requirements (M7.2): the service
(app/services/opportunity_requirements.py), the extract command's functions
(app/opportunities/extract.py), and what the seed does to requirements of a changed posting.

- Saving replaces one system's rows for one posting and leaves the other system's alone;
  an unknown posting raises `OpportunityNotFoundError`.
- `extract_with_rules` saves requirements for every committed posting.
- `extract_with_agent` saves the Opportunity Agent's checked answer as `multi_agent`
  rows; a run that fails keeps the previous rows and is listed.
"""

import json
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.profile import load_catalogue
from app.agents.runtime.orchestrator import RetryPolicy
from app.db.models import Opportunity, OpportunityRequirement
from app.llm.errors import ProviderUnavailableError
from app.opportunities.extract import extract_with_agent, extract_with_rules
from app.opportunities.requirements import (
    ExperienceRequirement,
    PostingRequirements,
    QualificationRequirement,
    SkillRequirement,
)
from app.opportunities.seed import SEED_FILE, Posting, load_seed, read_seed
from app.services.opportunities import OpportunityNotFoundError, requirements_of
from app.services.opportunity_requirements import save_requirements
from app.skills.index import load_index
from app.skills.taxonomy import load_taxonomy
from tests.llm.fakes import ScriptedProvider

TEXT = "Required\n- Python and SQL.\n- Student in computer science.\n\nNice to have: Docker.\n"
POSTING = Posting(
    id="o01",
    source="made_up",
    title="Backend Intern",
    organization="A start-up",
    kind="internship",
    location=None,
    language="en",
    url=None,
    posted_on=None,
    description=TEXT,
)
FOUND = PostingRequirements(
    skills=[
        SkillRequirement(skill_id="python", importance="required", raw_text="Python and SQL."),
        SkillRequirement(skill_id="docker", importance="nice_to_have", raw_text="Docker."),
    ],
    experience=[ExperienceRequirement(importance="required", raw_text="x", min_years=0.5)],
    qualifications=[
        QualificationRequirement(importance="required", raw_text="Student in computer science.")
    ],
)


@pytest.fixture
def posting(db_session: Session) -> Opportunity:
    load_taxonomy(db_session)
    load_seed(db_session, [POSTING])
    return db_session.scalars(select(Opportunity)).one()


def test_saved_requirements_come_back_by_kind(db_session: Session, posting: Opportunity) -> None:
    assert save_requirements(db_session, posting.id, FOUND, produced_by="rules") == 4
    rows = requirements_of(db_session, posting.id)
    assert [(r.kind, r.skill_id, r.importance) for r in rows] == [
        ("skill", "python", "required"),
        ("skill", "docker", "nice_to_have"),
        ("experience", None, "required"),
        ("qualification", None, "required"),
    ]
    assert rows[2].min_years == 0.5 and {r.produced_by for r in rows} == {"rules"}


def test_saving_again_replaces_only_that_systems_rows(
    db_session: Session, posting: Opportunity
) -> None:
    save_requirements(db_session, posting.id, FOUND, produced_by="rules")
    save_requirements(db_session, posting.id, FOUND, produced_by="multi_agent")
    only_python = PostingRequirements(skills=FOUND.skills[:1], experience=[], qualifications=[])
    save_requirements(db_session, posting.id, only_python, produced_by="multi_agent")
    assert len(requirements_of(db_session, posting.id, produced_by="rules")) == 4
    agent = requirements_of(db_session, posting.id, produced_by="multi_agent")
    assert [r.skill_id for r in agent] == ["python"]


def test_an_unknown_posting_raises(db_session: Session) -> None:
    with pytest.raises(OpportunityNotFoundError):
        save_requirements(db_session, uuid.uuid4(), FOUND, produced_by="rules")
    with pytest.raises(OpportunityNotFoundError):
        requirements_of(db_session, uuid.uuid4())


def test_rules_extract_every_committed_posting(db_session: Session) -> None:
    load_taxonomy(db_session)
    load_seed(db_session, read_seed(SEED_FILE))
    counts = extract_with_rules(db_session, load_index(db_session))
    assert counts.postings == len(read_seed(SEED_FILE)) and counts.failed == []
    for row in db_session.scalars(select(Opportunity)):
        kinds = {r.kind for r in requirements_of(db_session, row.id, produced_by="rules")}
        assert "skill" in kinds, row.title


def agent_reply(body: dict[str, object]) -> str:
    return json.dumps({"action": "final_answer", "answer": body})


def test_the_agents_answer_is_saved_as_multi_agent(
    db_session: Session, posting: Opportunity
) -> None:
    reply = agent_reply(
        {
            "skills": [
                {"skill_id": "python", "importance": "required", "raw_text": "Python and SQL."},
                {"skill_id": "docker", "importance": "nice_to_have", "raw_text": "Kubernetes."},
            ],
            "experience": [],
            "qualifications": [
                {"importance": "required", "raw_text": "Student in computer science."}
            ],
        }
    )
    counts = extract_with_agent(db_session, ScriptedProvider([reply]), load_catalogue(db_session))
    assert (counts.postings, counts.rows, counts.failed) == (1, 2, [])
    rows = requirements_of(db_session, posting.id, produced_by="multi_agent")
    # "Kubernetes." isn't in the posting, so the docker item was rejected by the checks
    assert [(r.kind, r.skill_id) for r in rows] == [("skill", "python"), ("qualification", None)]


def test_a_failed_agent_run_keeps_the_previous_rows(
    db_session: Session, posting: Opportunity
) -> None:
    save_requirements(db_session, posting.id, FOUND, produced_by="multi_agent")
    down = ScriptedProvider([ProviderUnavailableError("fake", "timeout")] * 3)
    no_wait = RetryPolicy(first_wait=0)
    counts = extract_with_agent(db_session, down, load_catalogue(db_session), retry=no_wait)
    assert counts.failed == [posting.id] and counts.rows == 0
    assert len(requirements_of(db_session, posting.id, produced_by="multi_agent")) == 4


def test_a_changed_posting_text_drops_its_requirements(
    db_session: Session, posting: Opportunity
) -> None:
    save_requirements(db_session, posting.id, FOUND, produced_by="rules")
    load_seed(db_session, [POSTING])  # same text: kept
    assert len(requirements_of(db_session, posting.id)) == 4
    load_seed(db_session, [POSTING.model_copy(update={"description": TEXT + "Git.\n"})])
    assert db_session.scalars(select(OpportunityRequirement)).all() == []
