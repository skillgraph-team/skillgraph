---
name: commands
description: 'Use when you need to run, test, lint, type-check, migrate, load data into, deploy or evaluate SkillGraph: the exact commands for the backend, frontend, Docker, data loaders, Assessment Agent review and evals.'
---

# Commands

(Confirmed in M0.2; update here if they change.)
- Start database: `docker compose up -d db`
- Backend deps: `cd backend && uv sync`
- Backend run: `cd backend && uv run uvicorn app.main:app --reload`
- Backend tests: `cd backend && uv run pytest`
- Backend lint/types: `cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app`
- Migrations: `cd backend && uv run alembic upgrade head` / new: `uv run alembic revision --autogenerate -m "<msg>"`
- Load the skill list (after migrations, and after changing a CSV): `cd backend && uv run python -m app.skills.taxonomy`
- Load the curated postings (after migrations, and after changing `eval/data/opportunities/postings.json`): `cd backend && uv run python -m app.opportunities.seed`
- Load the quiz question bank (after the skill list, and after changing `backend/app/assessments/data/`): `cd backend && uv run python -m app.assessments.bank` (`--check` only checks the files, no database)
- Load the practical tasks (after the skill list, and after changing `backend/app/assessments/tasks/`): `cd backend && uv run python -m app.assessments.practical` (`--check` only checks the folders)
- Grant or remove platform admin (D-023; no API for it): `cd backend && uv run python -m app.auth.admins grant|revoke <email>` / `list`
- Draft and review quiz questions with the Assessment Agent (drafts stay `pending` until approved): `cd backend && uv run python -m app.assessments.review draft --skill python --difficulty medium` (live model), then `list` / `show <id>` / `edit <id> file.json` / `approve <id> --by NAME` / `reject <id> --by NAME`
- New-match notifications (M13.10; daily, after the import): `cd backend && uv run python -m app.jobs.notifications notify [--hours 24] [--agent]`; weekly digest: `... digest`
- Delete profile views older than 12 months (sharing.md §4; daily): `cd backend && uv run python -m app.jobs.retention`
- Weekly re-sync (M12.6, D-044; run by `.github/workflows/resync.yml`): `cd backend && uv run python -m app.jobs.resync [--pace 30] [--max-agent-runs 20]`
- Import postings from Arbeitnow (D-022, M13.4; once a day, e.g. a host cron job): `cd backend && uv run python -m app.opportunities.importers arbeitnow --pages 3` (then the agent extraction below reads them)
- Extract the postings' requirements (after loading them): `cd backend && uv run python -m app.opportunities.extract --system rules` (the agent: `--system agent [--only ollama]`, needs `LLM_MODE=live` or `record`)
- Export the API description (after changing an endpoint; commit it): `cd backend && uv run python ../scripts/export_openapi.py` → `docs/openapi.json`
- New-sources check (M12.9; certificates, portfolio, LinkedIn): `cd backend && uv run python -m eval.new_sources --system rules|agents` (`agents` needs a live model)
- Slides (M10.6): `NODE_PATH=<folder with pptxgenjs>/node_modules node docs/presentation/build_slides.js` → `docs/presentation/skillgraph.pptx`
- Frontend: `cd frontend && npm install && npm run dev` / checks: `npm run lint && npm run check && npm test`
- Whole app in Docker (website + API on one address, http://localhost:8000; the demo backup): `docker compose up --build app`. Online version: `docs/deploy.md` (D-008)
- Eval (skills found, matching precision@k, completion, failures, time, cost, coordination overhead): `cd backend && uv run python -m eval.run --system <baseline|multi|agents>` (`multi` and `agents` need a live model: `LLM_MODE=live ... --only ollama`; `agents` alone took about 50 minutes locally; `--profiles p01,p12` runs a quick subset)
- Matching eval (labeled pairs): `cd backend && uv run python -m eval.match --system baseline` (the Matching Agent: `LLM_MODE=live ... --system agents --only ollama`)
- Try the LLM setup (one tiny live call, saves a cassette): `cd backend && uv run python -m app.llm.smoke [--only gemini|ollama]`
