# Project: SkillGraph

## What this is
An evidence-based skills platform for students and recent graduates. It extracts skills from a CV and GitHub, links every skill to the evidence behind it with a status (claimed / demonstrated / assessed / unverified), matches the profile against curated internships, and explains matches and gaps. A small multi-agent system (custom agent loop, no agent framework) does the analysis; fixed rules are the quick first pass and the fallback when an agent fails. It's a product, not a research comparison: there is no single-agent version (D-041). It works in English, French and Arabic (Arabic is right-to-left).

Full spec: `docs/SPEC.md`. Plan: `docs/MILESTONES.md`. Decisions: `docs/DECISIONS.md`. Terms: `docs/GLOSSARY.md`. Chatbot workflow: `docs/CHAT_KIT.md`. How to use the app (for users, kept current): `docs/USER_GUIDE.md`. Read those only when the current slice needs them.

## How we work (always follow)
- **One slice per session.** A slice is one GitHub issue (`M<n>.<k>`), one branch, one PR. Follow "Working on a slice" below. Don't start a second slice in the same session; suggest a fresh session (`/clear`) instead.
- **Spec before code, tests before implementation.** Restate the slice's tasks and "Done when" criteria, write or update the tests first, then implement the smallest change that passes them.
- **Run the checks, don't assume.** Use the commands below. Report actual output.
- **Never weaken, skip or delete a test to make it pass.** If a test looks wrong, say why and let the user decide.
- **No scope creep.** No drive-by refactors, no unrequested dependencies, no work from other slices. Put suggestions in the final report, not in the diff.
- **Decisions belong to the user.** Anything in `docs/DECISIONS.md` marked `Open`, or any hard-to-reverse choice (schema, protocol, library, storage), gets raised with 2 options + trade-offs + a recommendation. Record the user's choice in `docs/DECISIONS.md` with a one-line reason. Big decisions get their own session (see below).
- **Contracts have one owner.** Slices labelled `contract` (evidence model, schema, message envelope, API) define what everyone else codes against. Rasen approves them; changing a `Decided` contract needs the owner's approval in the PR. No whole-team sign-off (D-018).
- **Delegation level.** Always `Delegate` (you write, the user reviews), for Rasen (D-017) and for everyone else; don't ask. Switch to `Pair` or `Learn-first` only if the user asks for it.
- **Flag what's non-obvious.** Point out anything surprising in what you write. If asked, walk through code line by line. Nobody is required to be able to explain the code (D-018); the record (DECISIONS.md, PR review guides, issue summaries) is there for whoever wants the details.
- **Write for the reviewer.** Every PR (reviewed by Rasen) and every direct push by Rasen (as an issue comment, D-016) needs a plain-language "Review guide" and "How to test it manually" section a non-author can follow.
- **Keep the codebase easy to work on by hand.** Teammates often work by pasting files into a chatbot, so prefer small files, obvious names, one clear pattern per kind of thing (endpoint, service, test), and a short docstring at the top of each module saying what it's for.
- **Same approach failed twice → stop.** Diagnose the root cause and propose a different approach instead of stacking fixes.
- **Say plainly** when something is a workaround, a guess, or untested.

## Working on a slice
The user talks normally ("let's do M2.3", "this is done", "review PR 12"). Follow these steps without being asked.

**Every session, before any work** (a slice, a decision, a review, or any change to the repo). Do this unprompted at the start of each new session; teammates push in between, so never assume you've seen the latest state:
1. `git status`. Uncommitted changes → ask what to do first.
2. `git switch main && git pull && git fetch --prune`. Say which commits the pull brought in, and by whom (`git log --oneline --format="%h %an %s" ORIG_HEAD..HEAD`; skip if already up to date).
3. Open PRs: `gh pr list --state open --json number,title,author,headRefName,updatedAt`. Teammates' branches without a PR: `git branch -r --no-merged origin/main` (ignore `origin/HEAD`, and branches that already have a PR).
4. Give a 2–5 line summary: what's new on `main`, which PRs are waiting for Rasen's review, which branches are in progress. If the planned work touches the same slice or files as an open PR or branch, say so before starting. For Rasen: if teammates' PRs are waiting, offer to review them first, but don't block on it.
5. Later in a session, a hook (`scripts/session_check.py`, T-042) re-checks at most every 30 minutes and adds a "Teammate activity since the last check" note when something changed. When you see it, tell the user, pull, and re-read anything it affects before continuing.

**Starting** (the user names a slice, or asks what to work on: then suggest open slices whose `depends` are done):
1. Do "Every session, before any work" above.
2. Read only that slice's section in `docs/MILESTONES.md` and the files in its "Read first". Find its issue: `gh issue list --search "<id> in:title" --json number,title,assignees`. Assigned to someone else → stop and say so. A `depends` slice still open → say which and ask.
3. Assign it (`gh issue edit <n> --add-assignee @me`), set the board status (`python scripts/github_setup.py status <id> "In Progress"`), create the branch `m<n>.<k>-short-name` (not for Rasen, who works on `main`, D-016).
4. Restate goal, tasks and "Done when" in a few lines; raise any `Open` decision it needs. List the files and tests you plan to write, then wait for a go-ahead.
   - **Rasen (`rimRasen`) works autonomously (D-017):** you may pick the next unblocked slice yourself and start right away without waiting for a go-ahead. Stop and ask only for a big or hard-to-reverse decision (anything `Open` in `docs/DECISIONS.md`, a new library choice between real alternatives, schema, protocol, storage, security), with 2 options + trade-offs + a recommendation, then record the answer. Always `Delegate`: you write all the code. Because Rasen doesn't write it, the record is how Rasen keeps understanding it: technical choices log entries plus the issue summary are required, and for slices that touch agents, evidence or matching the summary also walks through how the logic works, step by step.

**Finishing** (the user says it's done or asks for a PR):
1. Run every check that applies (Commands below) and show real output. Go through "Done when" item by item and say how each is shown. Anything users see: present in en, fr and ar, and works right-to-left.
2. Diff too big to review in one sitting (~400+ lines outside generated files)? Say so and propose a split.
3. Add every technical choice the slice made (library, file layout, pattern, default value, workaround) to the "Technical choices log" in `docs/DECISIONS.md`: one T-numbered entry each with what, why and where. Rasen wants no black boxes. Update CLAUDE.md only if commands, architecture or conventions changed. If the slice changes anything a user sees or does, update `docs/USER_GUIDE.md` in the same commit (new section, move the feature out of "Coming later", update the "Last updated" line).
4. Who merges depends on who is working (D-016; check `gh api user --jq .login`):
   - **Rasen (`rimRasen`)**: no PR. Work on `main` (skip the branch in Starting step 3), commit `<ID>: <summary>` with `Closes #<issue>` in the body, and push to `main`. Then post a comment on the issue with the plain-language **Review guide**, **How to test it manually** and **Handoff** below, as the record of what changed and how to try it.
   - **Anyone else**: commit `<ID>: <summary>`, push the branch, and open the PR with `.github/pull_request_template.md` filled in, including `Closes #<issue>`, a plain-language **Review guide** (which files matter, what each change does, every concept a non-author needs), **How to test it manually**, and a **Handoff** a fresh session could continue from. Rasen reviews and merges it.
5. Report: what changed and why, what to review closely, what's unsure or untested, out-of-scope ideas, and the next 1–3 unblocked slices with a recommendation.

**Reviewing a PR** ("review PR 12"): `gh pr view` and `gh pr diff`, check it out, run the checks and `gh pr checks`. Review against its slice's "Done when", the architecture rules, the three-language rules, and tests that were bent to pass. Report a blunt verdict with must-fix items (file and line) separate from suggestions. Post a review only after the user confirms.

**A decision** ("let's decide D-005"): no implementation code in that session. Explain the question from scratch, give 2–3 options with trade-offs (cost must be $0; search the web for anything that may have changed), recommend one, wait for the choice, record it in `docs/DECISIONS.md` and open a small PR.

## Commands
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
- Draft and review quiz questions with the Assessment Agent (drafts stay `pending` until approved): `cd backend && uv run python -m app.assessments.review draft --skill python --difficulty medium` (live model), then `list` / `show <id>` / `edit <id> file.json` / `approve <id> --by NAME` / `reject <id> --by NAME`
- Extract the postings' requirements (after loading them): `cd backend && uv run python -m app.opportunities.extract --system rules` (the agent: `--system agent [--only ollama]`, needs `LLM_MODE=live` or `record`)
- Frontend: `cd frontend && npm install && npm run dev` / checks: `npm run lint && npm run check && npm test`
- Whole app in Docker (website + API on one address, http://localhost:8000; the demo backup): `docker compose up --build app`. Online version: `docs/deploy.md` (D-008)
- Eval (skills found, matching precision@k, completion, failures, time, cost, coordination overhead): `cd backend && uv run python -m eval.run --system <baseline|single|multi|agents>` (`single`, `multi` and `agents` need a live model: `LLM_MODE=live ... --only ollama`; `agents` alone took about 50 minutes locally; `--profiles p01,p12` runs a quick subset)
- Matching eval (labeled pairs): `cd backend && uv run python -m eval.match --system baseline` (the Matching Agent: `LLM_MODE=live ... --system agents --only ollama`)
- Try the LLM setup (one tiny live call, saves a cassette): `cd backend && uv run python -m app.llm.smoke [--only gemini|ollama]`

## Architecture
```
frontend/  (UI)  ->  backend/app/api  (FastAPI: auth, validation, permissions, ALL db writes)
                          |
                          v
                 backend/app/agents/runtime   (orchestrator, agent loop, messages, tools, retries, logs)
                 backend/app/agents/<name>.py (profile, evidence, opportunity, matching, development)
                          |  agents return structured results; services persist them
                          v
                 backend/app/db  (SQLAlchemy models, PostgreSQL)   backend/app/llm  (provider interface + record/replay)
backend/app/ingestion  (CV parsing, GitHub)    backend/app/skills  (taxonomy, rule-based baseline)
backend/eval  (labeled dataset, harness, results)
```
- **Agents never write to the database and never call external services directly.** They receive context, call tools the runtime gives them, and return a validated pydantic result. `app/services/*` persists results.
- **All LLM calls go through `app/llm`.** Nothing imports a provider SDK elsewhere. Tests run on recorded responses (cassettes) and never hit the network.
- **Every skill record keeps references to its evidence.** No skill without a source.
- Agent messages use the envelope in `app/agents/runtime/messages.py` (task_id, sender, recipient, task, context, expected_schema, status, result | error, language).

## Conventions
- Python 3.12, type hints everywhere, pydantic v2 for all data crossing a boundary (API, agent I/O, LLM output).
- Errors: raise domain exceptions in services; map to HTTP errors only in `app/api`. Never swallow exceptions silently.
- Agent limits are explicit: max steps, max retries, max tokens per run. No unbounded loops.
- **Three languages** (en, fr, ar; Arabic is right-to-left). No user-visible text hard-coded: interface text goes in `frontend/src/locales/{en,fr,ar}.json`, all three at once; the backend returns codes plus data, never sentences; agents write in the language passed to them; quotes from CVs and repos stay in their original language. CSS logical properties only (`margin-inline-start`, not `margin-left`). Terms and rules: `docs/design/localization.md`.
- **Styling (D-039):** colours, type and spacing only from `frontend/src/styles/tokens.css` (`var(--…)`, no raw values); reuse the shared classes in `frontend/src/styles/components.css` (see `/style-guide` in `npm run dev`) and add page rules only for layout.
- Config from environment variables (see `.env.example`). Secrets never in code, tests, logs or commits.
- Dependencies: add only when the slice needs them, and say so in the report.
- Tests next to the code they test under `backend/tests/` mirroring `app/`. Use factories and fixtures, not real CVs of real people.
- Branches: `m<n>.<k>-short-name`. Commits: `M<n>.<k>: <imperative summary>`. PR closes its issue (`Closes #<id>`).

## Do not touch without asking
- `.env`, `.env.*` (except `.env.example`), anything under `backend/eval/data/labels/` (hand-labeled ground truth)
- Existing Alembic migrations (add new ones instead)
- Agent message envelope and evidence status definitions once marked `Decided` in `docs/DECISIONS.md` (they are team contracts)
- `.github/`, `CLAUDE.md` workflow rules, `docs/SPEC.md` (propose changes in the report)

## Current status
Milestone: M0 (Foundation). Live task status is on the GitHub Project board, not here.
Updated only when a milestone closes. Per-session handoff notes go in the PR description.
