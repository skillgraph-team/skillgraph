# The whole app in one image (M10.1, D-008): the built website and the API, served from one
# address by backend/app/web.py. Used by Render (render.yaml) and by `docker compose up`.
#
#   docker build -t skillgraph .
#
# Settings come from environment variables at run time (.env.example lists them); none are
# baked into the image. docker/start.sh updates the database, then starts the server.

# 1. Build the website (static files in /app/frontend/dist).
FROM node:22-slim AS website
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. The backend, with the website's files next to it.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1
# Tesseract reads certificate images (M12.2, Rasen's choice on #96): English and French.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
# Dependencies first, so changing the code doesn't reinstall them.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --frozen --no-dev
COPY --from=website /app/frontend/dist /app/frontend/dist
# The agents' prompts (read at run time from the repo's docs/, as in development).
COPY docs/design/prompts/ /app/docs/design/prompts/
COPY docker/start.sh /app/start.sh

# Not root: a bug in the app can't change the image's own files.
RUN useradd --create-home skillgraph && mkdir -p /app/backend/storage \
    && chown -R skillgraph /app/backend/storage
USER skillgraph

EXPOSE 8000
CMD ["sh", "/app/start.sh"]
