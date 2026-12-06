"""A reference solution: to-dos kept in memory."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()
todos: dict[int, dict] = {}


class TodoIn(BaseModel):
    title: str


class TodoPatch(BaseModel):
    done: bool


@app.post("/todos", status_code=201)
def create(body: TodoIn) -> dict:
    todo = {"id": len(todos) + 1, "title": body.title, "done": False}
    todos[todo["id"]] = todo
    return todo


@app.get("/todos")
def list_todos() -> list[dict]:
    return list(todos.values())


@app.get("/todos/{todo_id}")
def get_todo(todo_id: int) -> dict:
    if todo_id not in todos:
        raise HTTPException(404)
    return todos[todo_id]


@app.patch("/todos/{todo_id}")
def patch_todo(todo_id: int, body: TodoPatch) -> dict:
    if todo_id not in todos:
        raise HTTPException(404)
    todos[todo_id]["done"] = body.done
    return todos[todo_id]
