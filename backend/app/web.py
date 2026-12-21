"""Production entry point (M10.1, D-008): the API and the built website from one address.

    cd backend && uv run uvicorn app.web:app      # after `cd frontend && npm run build`

- `/api/...`: the API (app/main.py), with `/api` taken off, exactly as the Vite dev proxy
  does in development. So the website calls the same paths in both.
- Any other path: a file of the built website (`WEB_DIR`, default `frontend/dist`) if
  there is one, otherwise the website's page (`index.html`), whose own router shows the
  right screen. The website's `/health` status page is one of these; the API's check is
  `/api/health`.

One address means one origin for the browser: the login cookie (SameSite=Lax, D-015)
works and no CORS setup is needed. Run it as one process, as app/main.py says (D-035).
Development keeps using `app.main:app` and the Vite dev server.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from app.config import get_settings
from app.main import app as api
from app.main import lifespan
from app.security_headers import add_security_headers


def create_web_app(web_dir: Path) -> FastAPI:
    # The API's startup work (closing interrupted runs) runs here: a mounted app's own
    # lifespan doesn't.
    web = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    web.mount("/api", api)
    add_security_headers(web, https=get_settings().cookie_secure)
    root = web_dir.resolve()
    index = root / "index.html"

    # HEAD too: the keep-awake job sends it (docs/deploy.md); Starlette drops the body.
    @web.api_route(
        "/{path:path}", methods=["GET", "HEAD"], include_in_schema=False, response_model=None
    )
    def website(path: str) -> FileResponse | JSONResponse:
        if not index.is_file():
            return JSONResponse({"detail": "the website isn't built"}, status_code=404)
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        return FileResponse(index)

    return web


app = create_web_app(get_settings().web_dir)
