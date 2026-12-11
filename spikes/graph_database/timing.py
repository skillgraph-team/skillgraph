"""Graph-database spike (M16.5): times SkillGraph's heaviest relational queries on generated
data at the demo size, 10× and 100×, to decide with numbers whether skill relations should
move to a graph database (PROJECT_REPORT §5.4, docs/spikes/graph-database.md).

    cd backend && uv run python ../spikes/graph_database/timing.py --scales 1 10 100

It creates (and drops first) its own database, `skillgraph_spike`, on the same server as
the test database, migrates it, loads the real skill list (245 skills, 258 relations) and
the curated postings, and generates made-up students. Never your development data.

Demo size (scale 1): the curated postings (read by the rules) and 20 students with 12
skills each, 2 pieces of evidence per skill from a CV and a repository; about a third of
students hidden, the rest sharing `skills` or `skills_with_evidence`. Scale n multiplies
postings and students by n.

Timed (median of 5 runs after one warm-up), all through the real code:
- candidate_search: M14.3 search for python + sql (a recruiter's heaviest read);
- graph_view: M16.4 relations + the user's skills (one student);
- rules_matching: M7.3 matching one student against every posting (writes the matches);
- posting_search: M13.6 search with a word;
- cohort_counts: an M15-style aggregate, sharing students per skill and status (SQL);
- under_databases: students with any skill below "databases", a recursive walk down
  the skill list (SQL `WITH RECURSIVE`): the graph-shaped query.
Results: printed as a table and saved to spikes/graph_database/results.json.
"""

import argparse
import json
import random
import statistics
import sys
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, func, insert, select, text
from sqlalchemy.orm import Session

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.db.models import (  # noqa: E402
    Education,
    Evidence,
    Membership,
    Opportunity,
    Organization,
    Profile,
    Skill,
    Source,
    User,
    UserSkill,
    UserSkillEvidence,
)
from app.opportunities.extract import extract_with_rules  # noqa: E402
from app.opportunities.seed import SEED_FILE, load_seed, read_seed  # noqa: E402
from app.services import candidates  # noqa: E402
from app.services.candidates import CandidateQuery  # noqa: E402
from app.services.matches import match_all_with_rules  # noqa: E402
from app.services.opportunity_search import SearchFilters, search_opportunities  # noqa: E402
from app.services.skill_graph import skill_relations  # noqa: E402
from app.services.skill_profile import list_skills  # noqa: E402
from app.skills.index import load_index  # noqa: E402
from app.skills.taxonomy import load_taxonomy  # noqa: E402

SPIKE_DB = "skillgraph_spike"
STUDENTS = 20
SKILLS_PER_STUDENT = 12
RUNS = 5
RESULTS = Path(__file__).with_name("results.json")

COHORT_SQL = text(
    """
    SELECT us.skill_id, us.status, count(*)
    FROM user_skills us JOIN profiles p ON p.user_id = us.user_id
    WHERE p.sharing_level <> 'hidden' AND NOT us.hidden
    GROUP BY us.skill_id, us.status
    """
)
UNDER_SQL = text(
    """
    WITH RECURSIVE below(id) AS (
        SELECT 'databases'::varchar
        UNION SELECT r.child_id FROM skill_relations r JOIN below b ON r.parent_id = b.id
    )
    SELECT count(DISTINCT user_id) FROM user_skills WHERE skill_id IN (SELECT id FROM below)
    """
)


def fresh_database() -> Engine:
    server = get_settings().test_database_url.rsplit("/", 1)[0]
    admin = create_engine(f"{server}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {SPIKE_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {SPIKE_DB}"))
    admin.dispose()
    url = f"{server}/{SPIKE_DB}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


def generate(session: Session, scale: int, rng: random.Random) -> dict[str, int]:
    load_taxonomy(session)
    skill_ids = sorted(session.scalars(select(Skill.id)))
    load_seed(session, read_seed(SEED_FILE))
    session.flush()
    if scale > 1:  # copies of the curated postings, same text, numbered titles
        session.execute(
            text(
                """
                INSERT INTO opportunities (id, title, organization, kind, location,
                    description, language, url, posted_on)
                SELECT gen_random_uuid(), o.title || ' #' || n, o.organization, o.kind,
                    o.location, o.description, o.language, o.url, o.posted_on
                FROM opportunities o, generate_series(1, :copies) AS n
                """
            ),
            {"copies": scale - 1},
        )
    extract_with_rules(session, load_index(session))

    now = datetime.now(UTC)
    users, profiles, education, sources, evidence, user_skills, links = ([] for _ in range(7))
    for n in range(STUDENTS * scale):
        user_id, profile_id = uuid.uuid4(), uuid.uuid4()
        cv, repo = uuid.uuid4(), uuid.uuid4()
        users.append({"id": user_id, "email": f"s{n}@spike.example", "password_hash": "x"})
        level = rng.choices(["hidden", "skills", "skills_with_evidence"], [1, 1, 1])[0]
        profiles.append({"id": profile_id, "user_id": user_id, "sharing_level": level,
                         "sharing_consent_at": None if level == "hidden" else now})  # fmt: skip
        education.append({"id": uuid.uuid4(), "profile_id": profile_id, "institution": "U",
                          "degree": "Licence", "field_of_study": "Computer science"})  # fmt: skip
        sources += [
            {"id": cv, "user_id": user_id, "kind": "cv", "title": "cv.pdf"},
            {"id": repo, "user_id": user_id, "kind": "github_repo", "title": "repo"},
        ]
        for skill_id in rng.sample(skill_ids, SKILLS_PER_STUDENT):
            us_id = uuid.uuid4()
            status = rng.choices(["claimed", "demonstrated", "assessed"], [5, 4, 1])[0]
            confidence = rng.choice(["low", "medium", "high"])
            user_skills.append({"id": us_id, "user_id": user_id, "skill_id": skill_id,
                                "status": status, "confidence": confidence,
                                "produced_by": "rules"})  # fmt: skip
            for source_id, kind, reason in ((cv, "cv_skills_list", "named_in_list"),
                                            (repo, "repo_code", "concrete_work")):  # fmt: skip
                ev_id = uuid.uuid4()
                evidence.append({"id": ev_id, "user_id": user_id, "source_id": source_id,
                                 "type": kind, "quote": skill_id, "language": "en"})  # fmt: skip
                links.append({"user_skill_id": us_id, "evidence_id": ev_id, "user_id": user_id,
                              "judgement": "supports", "reason_code": reason})  # fmt: skip
    for model, rows in ((User, users), (Profile, profiles), (Education, education),
                        (Source, sources), (Evidence, evidence), (UserSkill, user_skills),
                        (UserSkillEvidence, links)):  # fmt: skip
        for start in range(0, len(rows), 5000):
            session.execute(insert(model), rows[start : start + 5000])
    session.commit()
    return {
        "students": len(users),
        "postings": session.scalar(select(func.count()).select_from(Opportunity)) or 0,
        "user_skills": len(user_skills),
        "evidence": len(evidence),
    }


def employer(session: Session) -> tuple[User, uuid.UUID]:
    member = User(email="recruiter@spike.example", password_hash="x")
    org = Organization(name="Spike Co", kind="employer", verified_at=datetime.now(UTC))
    session.add_all([member, org])
    session.flush()
    session.add(Membership(user_id=member.id, organization_id=org.id, role="member"))
    session.commit()
    return member, org.id


def timed(action: Callable[[], Any]) -> float:
    action()  # warm-up
    runs = []
    for _ in range(RUNS):
        start = time.perf_counter()
        action()
        runs.append(time.perf_counter() - start)
    return round(statistics.median(runs) * 1000, 1)


def run_scale(scale: int) -> dict[str, Any]:
    engine = fresh_database()
    rng = random.Random(scale)
    with Session(engine) as session:
        start = time.perf_counter()
        sizes = generate(session, scale, rng)
        sizes["generate_seconds"] = round(time.perf_counter() - start, 1)
        member, org_id = employer(session)
        student = session.scalars(select(User).where(User.email == "s0@spike.example")).one()
        candidates.SEARCHES_PER_HOUR = 10**9
        query = CandidateQuery(skills=["python", "sql"])
        secret = get_settings().secret_key
        ms = {
            "candidate_search": timed(
                lambda: candidates.search(session, member, org_id, query, secret=secret)
            ),
            "graph_view": timed(
                lambda: (skill_relations(session, student), list_skills(session, student))
            ),
            "rules_matching": timed(lambda: match_all_with_rules(session, student)),
            "posting_search": timed(
                lambda: search_opportunities(
                    session, student, SearchFilters(q="python"), page=1, page_size=20
                )
            ),
            "cohort_counts": timed(lambda: session.execute(COHORT_SQL).all()),
            "under_databases": timed(lambda: session.execute(UNDER_SQL).scalar()),
        }
        session.rollback()
    engine.dispose()
    return {"scale": scale, "sizes": sizes, "milliseconds": ms}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scales", type=int, nargs="+", default=[1, 10, 100])
    args = parser.parse_args()
    results = []
    for scale in args.scales:
        result = run_scale(scale)
        results.append(result)
        print(json.dumps(result), flush=True)
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    names = list(results[0]["milliseconds"])
    print("\n| query (ms) | " + " | ".join(f"×{r['scale']}" for r in results) + " |")
    print("|---|" + "---|" * len(results))
    for name in names:
        print(f"| {name} | " + " | ".join(str(r["milliseconds"][name]) for r in results) + " |")


if __name__ == "__main__":
    main()
