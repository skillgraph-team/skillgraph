#!/bin/sh
# Starts the app in its container (Dockerfile, M10.1). Every step is safe to repeat, so it
# runs on every start: a new deploy brings the database up to date by itself.
set -e
cd /app/backend
echo "1/4 database tables (migrations)"
alembic upgrade head
echo "2/4 skill list"
python -m app.skills.taxonomy
echo "3/4 internship postings and their requirements"
python -m app.opportunities.seed
python -m app.opportunities.extract --system rules
echo "4/4 server on port ${PORT:-8000}"
# One process (D-035): agent runs live in its threads.
exec uvicorn app.web:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers \
    --forwarded-allow-ips "*"
