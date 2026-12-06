# SkillGraph practical task: a to-do REST API (FastAPI)

**English.** In `app.py`, add these endpoints to the FastAPI `app`, keeping the to-dos in memory:
`POST /todos` with `{"title": ...}` → 201 and `{"id", "title", "done": false}`; `GET /todos` → the list;
`GET /todos/{id}` → one to-do, or 404; `PATCH /todos/{id}` with `{"done": true}` → the updated to-do.
Push your code: GitHub runs the tests (tab **Actions**), and SkillGraph reads the result. Don't change `tests/` or `.github/`.

**Français.** Dans `app.py`, ajoutez ces points d'accès à l'`app` FastAPI, en gardant les tâches en mémoire :
`POST /todos` avec `{"title": ...}` → 201 et `{"id", "title", "done": false}` ; `GET /todos` → la liste ;
`GET /todos/{id}` → une tâche, ou 404 ; `PATCH /todos/{id}` avec `{"done": true}` → la tâche modifiée.
Poussez votre code : GitHub lance les tests (onglet **Actions**) et SkillGraph lit le résultat. Ne modifiez pas `tests/` ni `.github/`.
