"""GET /roles (M21.1): the roles the user fits, with their skills and internships."""

from typing import Any

from fastapi.testclient import TestClient

from tests.api.test_matches import postings, student  # noqa: F401  (fixtures)
from tests.api.test_profile import sign_up


def roles(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/roles")
    assert response.status_code == 200, response.text
    return list(response.json())


def test_roles_come_best_first_with_their_skills(student: TestClient) -> None:  # noqa: F811
    found = roles(student)
    assert found
    order = [("strong", "partial", "weak").index(r["category"]) for r in found]
    assert order == sorted(order)
    for role in found:
        assert set(role["names"]) == {"en", "fr", "ar"}
        assert "score" not in role  # a category, never a percentage
        required = [
            s
            for group in ("matched", "to_strengthen", "missing")
            for s in role[group]
            if s["importance"] == "required"
        ]
        assert len(required) == role["required_total"]
        assert role["required_matched"] <= role["required_total"]


def test_internships_show_under_the_role_they_are_for(student: TestClient) -> None:  # noqa: F811
    assert all(r["opportunities"] == [] for r in roles(student))  # not matched yet
    good = {
        m["opportunity"]["id"] for m in student.post("/matches").json() if m["category"] != "weak"
    }
    shown = [o for r in roles(student) for o in r["opportunities"]]
    assert shown
    assert {o["id"] for o in shown} <= good
    assert all(len(r["opportunities"]) <= 3 for r in roles(student))


def test_a_hidden_skill_does_not_count(student: TestClient) -> None:  # noqa: F811
    for skill in student.get("/skills").json():
        assert student.patch(f"/skills/{skill['id']}", json={"hidden": True}).status_code == 200
    assert roles(student) == []


def test_a_cv_alone_is_only_the_students_own_words(student: TestClient) -> None:  # noqa: F811
    matched = [r for r in roles(student) if r["required_matched"] > 0]
    assert matched
    assert all(r["self_described_only"] for r in matched)


def test_without_skills_or_a_login(client: TestClient) -> None:
    assert client.get("/roles").status_code == 401
    sign_up(client, "new@example.com")
    assert roles(client) == []
