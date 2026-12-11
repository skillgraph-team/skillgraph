"""How a user's skills group in the skill list, for the graph view (M16.4). Needs the
test database.

Skill list: postgresql → sql → databases, and mysql → sql; python on its own.
The user has postgresql and python, and has hidden mysql.
"""

from sqlalchemy.orm import Session

from app.db.models import SkillRelation
from app.services.skill_graph import skill_relations
from tests.db.factories import make_skill, make_user, make_user_skill


def test_groups_are_the_ancestors_of_the_shown_skills(db_session: Session) -> None:
    skills = {
        name: make_skill(db_session, id=name, name_en=name.title(), name_fr=name, name_ar=name)
        for name in ("postgresql", "mysql", "sql", "databases", "python")
    }
    for child, parent in (("postgresql", "sql"), ("mysql", "sql"), ("sql", "databases")):
        db_session.add(SkillRelation(child_id=child, parent_id=parent))
    user = make_user(db_session)
    for name in ("postgresql", "python"):
        make_user_skill(db_session, user, skills[name])
    make_user_skill(db_session, user, skills["mysql"], hidden=True)
    db_session.flush()

    graph = skill_relations(db_session, user)

    assert [g.skill_id for g in graph.groups] == ["databases", "sql"]
    assert graph.groups[1].names["en"] == "Sql"
    assert {(r.child_id, r.parent_id) for r in graph.relations} == {
        ("postgresql", "sql"),
        ("sql", "databases"),
    }


def test_another_users_skills_are_not_used(db_session: Session) -> None:
    child = make_skill(db_session, id="postgresql")
    make_skill(db_session, id="sql")
    db_session.add(SkillRelation(child_id="postgresql", parent_id="sql"))
    make_user_skill(db_session, make_user(db_session), child)
    db_session.flush()

    graph = skill_relations(db_session, make_user(db_session))

    assert (graph.groups, graph.relations) == ([], [])
