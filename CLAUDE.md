# Project: SkillGraph

## What this is
An evidence-based skills platform for students and recent graduates: it extracts skills from a CV and GitHub, links each skill to its evidence with a status (claimed / demonstrated / assessed / unverified), matches the profile against curated internships, and explains matches and gaps. A small multi-agent system (custom agent loop, no framework) does the analysis; fixed rules are the quick first pass and the fallback when an agent fails. A product, not a research comparison: no single-agent version (D-041). English, French and Arabic (Arabic is right-to-left).

Docs, read only what the slice needs: `docs/SPEC.md`; plan `docs/MILESTONES.md` (index; slices in `docs/milestones/M<n>.md`); decisions `docs/DECISIONS.md`; technical choices `docs/techlog/`; terms `docs/GLOSSARY.md`; chatbot workflow `docs/CHAT_KIT.md`; user guide `docs/USER_GUIDE.md` (kept current).

## How we work (always follow)
- **One slice per session** (one issue `M<n>.<k>`, one branch, one PR); for another, suggest `/clear`.
- **Spec, then tests, then code:** restate tasks and "Done when", write the tests, then the smallest change that passes.
- **Run the checks, don't assume;** report actual output.
- **Never weaken, skip or delete a test to pass;** if one looks wrong, say why and let the user decide.
- **No scope creep** (no drive-by refactors, unrequested dependencies, other slices' work); suggestions go in the report.
- **Decisions belong to the user:** anything `Open` in DECISIONS.md or hard to reverse (schema, protocol, library, storage) gets 2 options + trade-offs + a recommendation; record the choice with a one-line reason. Big ones get their own session (skill `decide`).
- **Contracts** (evidence model, schema, envelope, API) are approved by Rasen; changing a `Decided` one needs the owner's approval in the PR (D-018).
- **Always `Delegate`** (you write, the user reviews; D-017); `Pair`/`Learn-first` only on request.
- **Flag what's non-obvious;** explain code line by line if asked. The record (DECISIONS, techlog, PR guides, issue summaries) holds the details (D-018).
- **Every PR, and every direct push by Rasen (issue comment, D-016),** has a plain-language "Review guide" and "How to test it manually".
- **Easy to work on by hand:** small files, obvious names, one pattern per kind of thing, a docstring atop each module.
- **Same approach failed twice → stop,** find the root cause, try another approach.
- **Say plainly** when something is a workaround, a guess or untested.

## Working on a slice
The user talks normally ("let's do M2.3", "this is done", "review PR 12"); follow these steps unasked.

**Every session, before any work** (slice, decision, review or any repo change), unprompted; teammates push in between:
1. `git status`. Uncommitted changes → ask what to do first.
2. `git switch main && git pull && git fetch --prune`; say which commits came in, by whom (`git log --oneline --format="%h %an %s" ORIG_HEAD..HEAD`; skip if up to date).
3. Open PRs: `gh pr list --state open --json number,title,author,headRefName,updatedAt`. Teammates' branches without a PR: `git branch -r --no-merged origin/main` (ignore `origin/HEAD` and branches with a PR).
4. 2–5 line summary: what's new on `main`, PRs waiting for Rasen, branches in progress; say if the planned work touches the same slice or files. For Rasen: offer to review waiting PRs first, without blocking on it.
5. Later, the hook `scripts/session_check.py` (T-042) adds a "Teammate activity since the last check" note at most every 30 minutes: tell the user, pull, and re-read what it affects.

**Starting** (the user names a slice, or asks what to work on: suggest open slices whose `depends` are done):
1. Do "Every session" above.
2. Read only that slice (`grep -n '### M<n>.<k>' docs/milestones/M<n>.md`, then that part) and its "Read first" files. Find its issue: `gh issue list --search "<id> in:title" --json number,title,assignees`. Assigned to someone else → stop and say so. A `depends` slice still open → say which and ask.
3. Assign it (`gh issue edit <n> --add-assignee @me`), set the board (`python scripts/github_setup.py status <id> "In Progress"`), create branch `m<n>.<k>-short-name` (not for Rasen, who works on `main`, D-016).
4. Restate goal, tasks and "Done when"; raise any `Open` decision; list the files and tests you plan; wait for a go-ahead.
   - **Rasen (`rimRasen`) works autonomously (D-017):** pick the next unblocked slice yourself and start without waiting. Stop and ask only for a big or hard-to-reverse decision (anything `Open`, a library choice between real alternatives, schema, protocol, storage, security), with 2 options + trade-offs + a recommendation; record the answer. Rasen doesn't write the code, so the record is how Rasen understands it: techlog entries plus the issue summary are required, and for slices touching agents, evidence or matching the summary walks through the logic step by step.

**Then:** finishing → skill `finish-slice`; reviewing a PR → skill `review-pr`; a decision session → skill `decide`; every command (run, test, lint, migrate, load data, eval) → skill `commands`.

## Token budget
- Never read big docs or locale files whole (`docs/DECISIONS.md`, `docs/milestones/`, `docs/techlog/`, `frontend/src/locales/*.json`): `grep -n`, then Read with offset/limit, or a script.
- Run checks quietly (`pytest -q`, `ruff check --quiet`, `mypy` with no extra flags); show only the summary lines, or the full output of a failure.
- Run long evals (`eval.run`, `eval.match` with live models) outside the session; read only the results file.
- Techlog entries only for non-obvious choices, 3 lines max.
- For Rasen, no Handoff section in issue comments: the review guide and test steps are enough.
- Suggest `/clear` after each slice.

## Architecture
`frontend/` → `backend/app/api` (FastAPI: auth, validation, permissions, ALL db writes) → `app/agents/runtime` (orchestrator, loop, messages, retries, logs) and `app/agents/<name>.py` → `app/services` persist → `app/db` (SQLAlchemy, PostgreSQL). Also `app/llm` (providers, record/replay), `app/ingestion` (CV, GitHub), `app/skills` (taxonomy, rules), `backend/eval`.
- **Agents never write to the database or call external services:** they get everything in their context and return a validated pydantic result; `app/services/*` persists it.
- **All LLM calls go through `app/llm`;** tests use recorded responses (cassettes), never the network.
- **Every skill record keeps references to its evidence.** No skill without a source.
- Agent messages use the envelope in `app/agents/runtime/messages.py`.

## Conventions
- Python 3.12, type hints everywhere, pydantic v2 for all data crossing a boundary (API, agent I/O, LLM output).
- Errors: domain exceptions in services, mapped to HTTP errors only in `app/api`. Never swallow exceptions silently.
- Agent limits are explicit: max steps, retries, tokens per run. No unbounded loops.
- **Three languages** (en, fr, ar; Arabic right-to-left). No hard-coded user-visible text: interface text goes in `frontend/src/locales/{en,fr,ar}.json`, all three at once, with `python scripts/locale_keys.py`; the backend returns codes plus data, never sentences; agents write in the language passed to them; quotes from CVs and repos stay in their original language. CSS logical properties only (`margin-inline-start`, not `margin-left`). Terms and rules: `docs/design/localization.md`.
- **Styling (D-039):** colours, type and spacing only from `frontend/src/styles/tokens.css` (`var(--…)`); reuse the shared classes in `frontend/src/styles/components.css` (`/style-guide` in `npm run dev`); page rules only for layout.
- Config from environment variables (`.env.example`). Secrets never in code, tests, logs or commits.
- Dependencies only when the slice needs them; say so in the report.
- Tests under `backend/tests/`, mirroring `app/`; factories and fixtures, never real people's CVs.
- Branches `m<n>.<k>-short-name`; commits `M<n>.<k>: <imperative summary>`; the PR closes its issue (`Closes #<id>`).

## Do not touch without asking
- `.env`, `.env.*` (except `.env.example`), anything under `backend/eval/data/labels/` (hand-labeled ground truth).
- Existing Alembic migrations (add new ones instead).
- The agent message envelope and evidence status definitions once `Decided` in `docs/DECISIONS.md` (team contracts).
- `.github/`, CLAUDE.md's workflow rules, `docs/SPEC.md` (propose changes in the report).

## Current status
Milestones overlap, so no single one is current. All slices closed: M2, M5, M8, M12, M13, M18. The rest of M0–M16 still have open slices (`gh issue list --state open`); M17 (optional) not started. Live task status is on the GitHub Project board. Updated only when a milestone closes; per-session handoff notes go in the PR description.
