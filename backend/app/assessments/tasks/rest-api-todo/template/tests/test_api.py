"""The task's tests, through FastAPI's test client. SkillGraph only counts a run where
this file is unchanged."""

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_creating_a_todo_answers_201_with_its_fields() -> None:
    response = client.post("/todos", json={"title": "Write tests"})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Write tests" and body["done"] is False and "id" in body


def test_the_list_contains_created_todos() -> None:
    created = client.post("/todos", json={"title": "Read the docs"}).json()
    assert created in client.get("/todos").json()


def test_one_todo_can_be_read_back() -> None:
    created = client.post("/todos", json={"title": "Ship it"}).json()
    assert client.get(f"/todos/{created['id']}").json() == created


def test_an_unknown_todo_is_404() -> None:
    assert client.get("/todos/999999").status_code == 404


def test_patch_marks_a_todo_done() -> None:
    created = client.post("/todos", json={"title": "Finish"}).json()
    response = client.patch(f"/todos/{created['id']}", json={"done": True})
    assert response.status_code == 200
    assert response.json()["done"] is True
