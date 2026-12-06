#!/bin/sh
# Starts the app in its container (Dockerfile, M10.1). Every step is safe to repeat, so it
# runs on every start: a new deploy brings the database up to date by itself.
set -e
cd /app/backend
echo "1/5 database tables (migrations)"
alembic upgrade head
echo "2/5 skill list"
python -m app.skills.taxonomy
echo "3/5 internship postings and their requirements"
python -m app.opportunities.seed
python -m app.opportunities.extract --system rules
echo "4/5 quiz question bank and practical tasks"
python -m app.assessments.bank
python -m app.assessments.practical
echo "5/5 server on port ${PORT:-8000}"
# One process (D-035): agent runs live in its threads.
exec uvicorn app.web:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers \
    --forwarded-allow-ips "*"
