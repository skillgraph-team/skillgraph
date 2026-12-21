"""Training suggestions for a cohort (M15.4). Needs the test database; the LLM is
scripted (tests/llm/fakes.py), never the network.

Uses the generated university of test_cohort_analytics.py: cohort A (21 students, all
missing Docker, which the posting requires), cohort B (3 students, withheld).
- The agent gets aggregates only: no student, email or id.
- A suggestion citing the real figures is kept, in English, French and Arabic (with
  Arabic-Indic digits); one citing a wrong number, or none, falls back to the rules.
- Resources come only from the list; a withheld cohort gets nothing.
"""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.cohort_analytics import get_training_provider
from app.db.models import InstitutionLink, User
from app.main import app
from app.skills.resources import read_resources, resources_for
from tests.api.test_cohort_analytics import uni  # noqa: F401, F811 (fixture)
from tests.llm.fakes import ScriptedProvider

Uni = dict[str, Any]
"""The `uni` fixture's value (test_cohort_analytics.py)."""
DOCKER = [r.id for r in resources_for("docker", read_resources(), language="en", limit=4)]


def answer(why: str, suggestion: str = "Run a two-session Docker lab.", rid: str = "") -> str:
    body = {
        "suggestions": [
            {
                "skill_id": "docker",
                "suggestion": suggestion,
                "why": why,
                "resource_ids": [rid or DOCKER[0]],
            }
        ]
    }
    return json.dumps({"action": "final_answer", "answer": body})


def train(
    client: TestClient, institution: Uni, script: list[str], language: str = "en", cohort: str = "a"
):  # type: ignore[no-untyped-def]
    provider = ScriptedProvider(script)
    app.dependency_overrides[get_training_provider] = lambda: provider
    response = client.post(
        f"/organizations/{institution['id']}/analytics/training",
        json={
            "cohort_id": institution[cohort],
            "posting_ids": [institution["posting"]],
            "language": language,
        },
    )
    return response, provider


@pytest.mark.parametrize(
    ("language", "why", "suggestion"),
    [
        ("en", "21 of 21 students have no Docker.", "Run a two-session Docker lab."),
        (
            "fr",
            "21 étudiants sur 21 n'ont pas Docker.",
            "Organisez un atelier Docker en deux séances.",
        ),
        ("ar", "٢١ من أصل ٢١ طالبًا ليس لديهم Docker.", "نظّموا ورشة Docker على جلستين."),
    ],
)
def test_a_suggestion_citing_the_figures_is_kept(
    client: TestClient,
    uni: Uni,  # noqa: F811
    language: str,
    why: str,
    suggestion: str,
) -> None:
    response, _ = train(client, uni, [answer(why, suggestion)], language)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["explained_by"] == "agent" and body["students"] == 21
    [docker] = body["suggestions"]
    assert (docker["skill_id"], docker["written_by"], docker["why"]) == ("docker", "agent", why)
    assert docker["suggestion"] == suggestion
    assert docker["figures"]["missing"] == 21
    assert docker["resources"][0]["url"].startswith("https://")


@pytest.mark.parametrize(
    "why", ["15 of 21 students have no Docker.", "Most students have no Docker."]
)
def test_a_wrong_or_missing_figure_falls_back_to_the_rules(
    client: TestClient,
    uni: Uni,  # noqa: F811
    why: str,
) -> None:
    [docker] = train(client, uni, [answer(why)])[0].json()["suggestions"]
    assert docker["written_by"] == "rules"
    assert (docker["suggestion"], docker["why"]) == (None, None)
    assert docker["figures"]["missing"] == 21 and docker["resources"]


def test_only_listed_resources_are_kept(
    client: TestClient,
    uni: Uni,  # noqa: F811
) -> None:
    good = answer("21 of 21 students have no Docker.", rid="r999999")
    [docker] = train(client, uni, [good])[0].json()["suggestions"]
    assert docker["written_by"] == "agent" and docker["resources"] == []


def test_the_agent_sees_aggregates_only(
    client: TestClient,
    uni: Uni,  # noqa: F811
    db_session: Session,
) -> None:
    _, provider = train(client, uni, [answer("21 of 21 students have no Docker.")])
    seen = json.dumps([m.content for request in provider.requests for m in request])
    linked = db_session.scalars(select(InstitutionLink.user_id)).all()
    emails = db_session.scalars(select(User.email).where(User.id.in_(linked))).all()
    assert linked and emails
    for secret in [*(str(i) for i in linked), *emails]:
        assert secret not in seen
    assert "Data intern" in seen and "21" in seen


def test_a_failed_agent_falls_back_to_the_rules(
    client: TestClient,
    uni: Uni,  # noqa: F811
) -> None:
    body = train(client, uni, ["not json"] * 6)[0].json()
    assert body["explained_by"] == "rules"
    assert [s["written_by"] for s in body["suggestions"]] == ["rules"] * len(body["suggestions"])
    assert any(s["skill_id"] == "docker" for s in body["suggestions"])


def test_a_withheld_cohort_gets_nothing(
    client: TestClient,
    uni: Uni,  # noqa: F811
) -> None:
    response, provider = train(client, uni, [], cohort="b")
    assert response.json() == {
        "withheld": True,
        "students": None,
        "suggestions": [],
        "explained_by": "rules",
    }
    assert provider.requests == []


def test_a_resource_named_twice_is_listed_once(
    client: TestClient,
    uni: Uni,  # noqa: F811
) -> None:
    """Audit fix: the same resource id twice showed the same course twice."""
    twice = json.loads(answer("21 of 21 students have no Docker."))
    twice["answer"]["suggestions"][0]["resource_ids"] = [DOCKER[0], DOCKER[0]]
    [docker] = train(client, uni, [json.dumps(twice)])[0].json()["suggestions"]
    assert docker["written_by"] == "agent" and len(docker["resources"]) == 1
