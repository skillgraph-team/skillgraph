# Decisions

One entry per decision. Status is `Open`, `Proposed` (has a recommendation, waiting for a yes) or `Decided`. Work through one in its own session ("let's decide D-005"). Once `Decided`, change it only with a new entry that supersedes it.

Two kinds of entry:
- **D-numbers** (below): big or hard-to-reverse decisions, made by Rasen.
- **T-numbers** ([Technical choices log](#technical-choices-log), at the end): every smaller choice made while building, so nobody has to guess why the code looks the way it does. Each slice adds its own. To change one, add a new entry that replaces it.

| ID | Question | Status | Needed by |
|---|---|---|---|
| D-001 | How work is split into sessions and PRs | Decided | — |
| D-002 | Who owns the repo, and public or private | Decided | M0.1 |
| D-003 | Frontend framework | Decided | M0.4 |
| D-004 | Backend stack and tooling | Decided | M0.2 |
| D-005 | Which free LLM (hosted free tier vs local) | Decided | M2.1 |
| D-006 | Evidence model: types, statuses, confidence | Decided (contract) | M2.3 |
| D-007 | Agent message envelope | Decided (contract) | M2.5 |
| D-008 | Hosting for the demo: free cloud (Render + Neon), local Docker Compose as backup | Decided | M10.1 |
| D-009 | GitHub: public username only vs OAuth | Decided | M3.6 |
| D-010 | How work is split and claimed | Decided | — |
| D-011 | Which tools people use | Decided | — |
| D-012 | Languages: English, French, Arabic | Decided | M0.7, M2.8 |
| D-013 | Where real participants' CVs and labels live | Decided | M1.5 |
| D-014 | Is "assessed" produced in the MVP | Superseded by D-020 | M2.3 |
| D-015 | Login: token vs session cookie | Decided | M3.1 |
| D-016 | Who reviews and merges (supersedes part of D-010) | Decided | M0.5 |
| D-017 | How much Claude Code does on its own for Rasen | Decided | — |
| D-018 | Only Rasen's review gates teammates' work; no code-explanation rules | Decided | — |
| D-019 | Database schema v1 conventions (ids, fixed values, sub-records, skill names) | Decided (contract) | M2.4 |
| D-020 | Assessments: formats, passing, how "assessed" is produced (supersedes D-014) | Decided (contract) | M11.1 |
| D-021 | Where students' submitted code runs | Decided | M11.2 |
| D-022 | Where opportunities come from beyond hand curation | Open | M13.1 |
| D-023 | Roles and organizations | Open (contract) | M13.2 |
| D-024 | Email provider | Open | M13.9 |
| D-025 | What recruiters may see, and student consent | Open (contract) | M14.1 |
| D-026 | Institution data: linking, aggregates, minimum group size | Open (contract) | M15.1 |
| D-027 | Free and premium plans | Open | M16.1 |
| D-028 | How upgrades are paid for | Open | M16.2 |
| D-029 | MVP plus full product: M11–M16 are full milestones | Decided | — |
| D-030 | CVs and postings: English and French only; Arabic is interface-only (narrows D-012) | Decided | — |
| D-033 | Typed education and experience: education counts only through a certificate; experience counts like CV experience | Decided (contract) | M4.11, M12.2 |
| D-034 | LLM providers: Gemini first, Ollama as fallback (supersedes D-005's choice) | Decided | M2.2 |
| D-035 | Background runs: a thread pool inside the API process, not a separate worker | Decided | M5.7 |
| D-036 | The evaluation's correct answers (labels) are written by Claude Code | Decided | M1.6 |
| D-037 | How System B (one agent) does the same job as System C | Withdrawn by D-041 | M8.5 |
| D-038 | What the three-system evaluation compares: shared inputs, precision@k on labeled postings, no extraction for System B | Decided (Claude Code, autonomous mode; Rasen may overturn) | M9.1 |
| D-039 | How the interface is styled: plain CSS with design tokens, no UI library | Decided (Claude Code, autonomous mode; Rasen may overturn) | M10.7 |
| D-041 | No single-agent system: SkillGraph is a product, not a comparison (withdraws D-037) | Decided | — |
| D-040 | Self-service assessments are practice; only a person from an organization can make a skill `assessed` (amends D-020) | Decided (contract) | M11.8 |

---

### D-001 · One slice = one issue = one branch = one PR = one session
- **Status:** Decided (Rasen)
- **Choice:** Work is split into milestones (M0–M10) and slices (`M<n>.<k>`). Each slice is done in its own fresh session, following CLAUDE.md "Working on a slice".
- **Why:** keeps each session's context small, keeps diffs reviewable, and lets four people work in parallel without stepping on each other.

### D-002 · Repo owner and visibility
- **Status:** Decided (Rasen, 2026-11-17)
- **Choice:** A. Free GitHub organization `skillgraph-team`, public repo `skillgraph-team/skillgraph`.
- **Why:** branch rulesets on `main` are enforced for free on public repos, and the code doubles as portfolio work.
- **Options:**
  - **A. Free GitHub organization + public repo.** Everyone gets access through the org; branch rulesets (require PR + review + green CI on `main`) work for free on public repos. Code is visible to anyone, which is also portfolio value.
  - **B. Private repo (personal account or free org).** Code stays private, but rulesets on private repos need a paid plan (GitHub Pro is free through the GitHub Student Developer Pack, but only covers a personal account's repos), so on a free org `main` is protected by convention only.
- **Recommendation:** A, unless the team or supervisor wants the code private.

### D-003 · Frontend framework
- **Status:** Decided (Rasen, 2026-11-23)
- **Choice:** React + Vite + TypeScript.
- **Why:** the most examples and the most teammates able to review it, which matters for chatbot-assisted work; mature translation libraries with right-to-left support (D-012). The translation library itself is chosen in M0.7.
- **Options:** React + Vite + TypeScript (largest ecosystem, most examples, most likely known by teammates) vs SvelteKit + TypeScript (less code, simpler state, smaller ecosystem).
- **Recommendation:** React + Vite + TypeScript, mainly because more of the team can review it. Whichever is chosen needs a mature translation library with right-to-left support (D-012).

### D-004 · Backend stack and tooling
- **Status:** Decided (Rasen, 2026-11-23)
- **Choice:** Python 3.12, uv, FastAPI, pydantic v2 + pydantic-settings, SQLAlchemy 2 + Alembic, PostgreSQL 16 in Docker Compose, pytest, ruff, mypy.
- **Why:** matches the project report, all free, and agents + API live in one Python codebase.

### D-005 · LLM provider
- **Status:** Decided (2026-11-27, by Claude Code on the M2.1 spike's measured results). **The choice below is superseded by D-034** (Rasen, 2026-11-28): Gemini first, Ollama as fallback. The measurements and the model-agnostic rule still apply.
- **Choice:** **a local model through Ollama, `qwen2.5:7b`**, behind M2.2's provider interface. Groq's free tier (`llama-3.3-70b-versatile`) is the first upgrade to try once someone has a key.
- **Why:** measured on 5 test profiles × 3 answer languages (`docs/spikes/llm.md`): 100% valid JSON, 79% of statuses right, 97% of quotes word for word, 98% precision. `gemma3:4b` found more skills (83% vs 65%) but judged worse (71%), invented skill ids and got stuck in repeat loops in Arabic. Local costs nothing, has no rate limits for the eval, and keeps real CVs on the machine. The Gemini free tier allows human review of prompts and says not to send personal data, so it's out for real CVs.
- **Trade-offs accepted:** qwen misses about a third of the skills and judges French CVs worse (48–71% status ok vs 85–100% for English). M6 should make up for that with changes that help any model (clearer rules with French examples, "list every skill", judging the rule-based finders' candidates), not qwen-specific tricks. System C needs Ollama plus ~5 GB on whatever machine runs it (affects D-008). Tests never need it (record/replay).
- **Gemini free tier (`gemini-3.8-flash`), run later the same day:** judged perfectly on the 11 of 15 calls it answered (100% recall, status and quotes), but ~95 s per call, 4 calls failed (timeouts, "high demand"), and the ~20 requests/day quota ran out during the spike. Not usable for the eval (hundreds of calls per run) or real CVs (terms). It shows the rules work with a strong model, so a paid or stronger model is the natural upgrade.
- **Not measured:** Groq (no key). Running it takes two commands; switching is a config change after M2.2.
- **Model-agnostic (Rasen, 2026-11-27):** qwen is only the *current default*, not a design target. The platform must not be tuned to one model: it may move to paid APIs with stronger models later. So: provider and model come from config only (`LLM_PROVIDER`, `LLM_MODEL`); M2.2's interface must fit hosted paid APIs (keys, rate limits, costs) as well as Ollama; prompts state the rules plainly and never rely on one model's quirks; Ollama-only settings (like `num_ctx`) stay inside the Ollama provider. The eval should be able to re-run with any provider to compare.

### D-006 · Evidence model (contract)
- **Status:** Decided (Rasen, 2026-11-23). **Contract owner: Rasen.** M2.3 writes this up in full in `docs/design/evidence-model.md` (with worked examples); Rasen approves it (D-018). Changes after that need a new D-entry approved by the owner.
- **Why it matters:** the database (M2.4), the hand labels (M1.6), the rules baseline (M4.4), the agents (M6) and matching all use these exact definitions; if they differ, the evaluation numbers mean nothing.
- **Choices** (all recommendations accepted):
  1. **Evidence types: a fixed, detailed list.** `cv_skills_list`, `cv_summary`, `cv_experience`, `cv_project`, `cv_education`, `certificate`, `repo_language`, `repo_dependency`, `repo_code`, `repo_readme`, `manual_project`, `user_added`, `assessment`. *Why:* the status rules work per type, and labelers never have to guess which type applies. (`assessment` exists but nothing produces it in the MVP, D-014.)
  2. **Statuses form a ladder: unverified < claimed < demonstrated < assessed.** A skill gets the highest step its evidence reaches. *Unverified* = there is a hint, but the person doesn't state the skill and no work shows it (only inferred from related skills, or only weak evidence). A skill with no evidence at all is not stored ("no skill without a source"); the rules still return `unverified` for an empty evidence list (used for job requirements). *Why:* one clear order that labelers can apply and tests can check.
  3. **A CV project or job description can make a skill demonstrated,** if it names the skill used in concrete work ("built a REST API with FastAPI"). A vague mention ("familiar with Docker") stays claimed. *Why:* students with little GitHub still get credit for real work; confidence (choice 5) keeps one CV description at medium at most.
  4. **Status follows fixed rules from the evidence; the AI only judges each piece of evidence.** Each evidence link is marked `supports` or `weak` (by rules or an agent). Then: any `assessment` → assessed; at least one supporting work-type link (`repo_code`; `repo_language` above a share threshold in a repo the person wrote that isn't a fork; a concrete `cv_project` / `cv_experience`; `manual_project`) → demonstrated; at least one supporting claim-type link (`cv_skills_list`, `cv_summary`, `certificate`, `user_added`) → claimed; otherwise → unverified. `repo_dependency`, `repo_readme` and `cv_education` alone are not enough for demonstrated. *Why:* the AI can't over-claim, a validator can reject a "demonstrated" that cites no work-type evidence, and the three systems (A, B, C) differ only in how well they judge evidence, which is what the project measures. A certificate counts as claimed (finishing a course isn't doing the work) but raises confidence.
  5. **Confidence: low / medium / high.** *High* = at least 2 independent supporting links (different sources or different types). *Medium* = exactly one supporting link. *Low* = only weak or inferred evidence; unverified is always low. More supporting evidence never lowers confidence. *Why:* people can label it consistently, it translates as a key, and LLMs report short scales more reliably than 0–100 numbers. For charts, map it to 1/2/3.
  6. **Each evidence record stores the quote itself,** copied exactly and at most ~300 characters, plus where it came from (CV section or page; repo + file path + lines; dependency file), the source's detected language (`en` / `fr` / `ar` / other) and the source id. Quotes are never translated; the UI shows them as they are, with `lang` and `dir="auto"`. *Why:* stays valid if parsing changes, and agents and explanations can cite it by id. Deleting a user deletes it.
  7. **Users can hide, dispute or add a skill, but never raise a status.** A skill the user adds becomes `user_added` evidence, so at most claimed. *Why:* keeps statuses honest; the model only needs one type and a hidden/disputed flag. Building the feature is a later slice.
- **Worked example** (report §4.3): repo `shop-api` (90% Python, FastAPI routes, `psycopg` in requirements, SQL in the code), CV lists "Python, SQL" → Python demonstrated · high; SQL demonstrated · high; REST API development demonstrated · medium; PostgreSQL demonstrated · medium (the dependency alone would be weak); backend development unverified · low (inferred only).
- **Options considered:** detailed vs broad types; unverified as "inferred only" vs "claimed but checked"; CV descriptions as demonstrated vs claimed only; status by rules vs free agent judgement; three levels vs a 0–1 number vs both; stored quote vs pointer into the source; users can't vs can edit status. Full trade-offs are in the D-006 session notes on issue #17.

### D-007 · Agent message envelope (contract)
- **Status:** Decided (2026-11-24, by Claude Code under Rasen's standing instruction to keep working and take the recommended option; **Rasen to confirm or overturn**). **Contract owner: Rasen.** Code: `backend/app/agents/runtime/messages.py`.
- **Choices:**
  1. **One immutable message per task, copied at each status change.** `start()`, `succeed()`, `fail()` and `retry()` return a new copy; the run log saves each copy. *Why:* the whole life of a task can be replayed, and no code can change a message behind another's back. *Rejected:* separate request and reply messages (two shapes to keep in sync); one mutable object (history lost).
  2. **Status rules:** pending → running → succeeded / failed / retrying, and retrying → running (attempt + 1). succeeded and failed are final; any other move raises `InvalidTransitionError`.
  3. **`expected_schema` is the name of the answer model** (e.g. `evidence_judgements_v1`), not an inline JSON Schema. *Why:* short logs; the runtime looks the model up and builds the JSON Schema for the LLM when needed. *Rejected:* inline schema (huge, repeated in every log row).
  4. **Senders and recipients are a fixed list:** orchestrator, profile, evidence, opportunity, matching, development, single_agent (System B). *Why:* typos fail at once. *Rejected:* free text.
  5. **`context` and `result` are plain JSON; errors are a code + developer note + `retryable` flag.** *Why:* agents only see what they're given (no database objects), the log stores the envelope as is, and users never see raw error text.
- **Fields:** task_id, parent_task_id, sender, recipient, task, context, expected_schema, status, result | error, attempt, language, created_at, updated_at (as in SPEC).

### D-008 · Hosting
- **Status:** Decided (Rasen, 2026-12-02, in M10.1).
- **Rasen's rule:** "if the 500 gemini calls are enough during a presentation and a demo then we put it on a free cloud (I don't care about having clients right now); if it's not enough then local + tunnel."
- **The check:** one full walkthrough (build the profile, then find internships) takes about 30–40 LLM calls (measured in M9.2: 18.6 for the profile job, 14.5 for matching). Gemini's free tier allows 500 requests per model per day, so about 12 walkthroughs a day: enough for a presentation, its rehearsals and a demo. Rule met: **free cloud.**
- **Choice:** one **Render** free web service running the app from a Dockerfile (the built website and the API from the same address, so the login cookie works, D-015), and a **Neon** free PostgreSQL database (Render's free one is deleted after 30 days; Neon's doesn't expire). The same Dockerfile, in a **Docker Compose** file, runs the whole app on any laptop with one command: the backup for the presentation, with the Ollama fallback.
- **Options considered:** local only, or local plus a Cloudflare Tunnel link (full app with the Ollama fallback, but the laptop must stay on); an Oracle Always Free server (2 ARM cores, 12 GB since Oracle's 2026 cut; sign-ups often refused, and we'd run the server ourselves).
- **Consequences:**
  - **No local-model fallback in the cloud** (512 MB of memory): when Gemini is out of requests or overloaded, agent runs there fail with "the AI service is unavailable". The hosted app uses `gemini-3.5-flash-lite`: `gemini-3.8-flash` (the default) answered 503 "high demand" all of 2026-12-02. On presentation day, present from the cloud with the laptop's Compose version ready.
  - **The quota is per Google project and model:** evaluation runs with the same key use up the demo's requests. Give the hosted app its own key from a separate Google project, or run no evaluation on demo days.
  - Render's free service sleeps after 15 minutes without visits; the first visit then takes about a minute. Open it a few minutes before a demo. It has 512 MB and a tenth of a CPU: fine for an app whose heavy work is the remote LLM.
  - Uploaded CV files don't survive a restart (no free disk). Nothing reads them after upload (the text is in the database), so only the copy of the file is lost.
  - An agent run in progress dies if the service restarts or goes to sleep (D-035: runs live in the API process); it's marked `interrupted`, and the user starts it again.

### D-009 · GitHub integration
- **Status:** Decided in M3.6 (2026-11-26), recommendation taken under Rasen's standing instruction (autonomous mode); Rasen can overturn it.
- **Options:** public data by username (no secrets, simplest, can't see private repos) vs GitHub OAuth (proves account ownership, sees private repos, more work and a client secret to manage).
- **Choice:** public data by username. The import reads only public repos owned by that username, without logging in to GitHub. An optional `GITHUB_TOKEN` (the server's own token, not the user's) only raises the rate limit.
- **Why:** no client secret, no OAuth app to register, nothing to store per user, $0. Private repos aren't needed for an internship profile.
- **Consequence:** it doesn't prove the account belongs to the user. Anyone could type a stranger's username. The evidence model already says so (§3.2); OAuth can be added later without changing how repos are stored.

### D-010 · How work is split and claimed
- **Status:** Decided (Rasen)
- **Choice:** no fixed roles and no split by tool. Anyone takes any slice whose dependencies are done, by assigning themselves on the board. Assigned = in progress, merged PR = done. A claim with no commit for 3 days can be taken over after a message in the group chat. Every PR is approved by someone other than its author. Slices marked `contract` need the whole team's approval, and later changes need the named contract owner's.
- **Why:** splitting by who has which tool added complexity without helping. What matters is that every slice is clear on its own: Goal, Why, Read first, Tasks, Done when.
- **Superseded in part by D-016** (who reviews and merges) **and D-018** (contracts no longer need the whole team's approval).

### D-011 · Which tools people use
- **Status:** Decided (Rasen)
- **Choice:** each member uses what they have: Rasen uses Claude Code; teammates use the Claude chatbot (with a local setup, VS Code and GitHub Desktop for code, `docs/CHAT_KIT.md`) or any other agent (`AGENTS.md`). The workflow and the rules are the same for everyone.
- **Watch:** chatbot coding is slower and more error-prone on slices that touch many files. If one stalls, anyone can pick it up or pair on it.

### D-012 · Languages: English, French and Arabic
- **Status:** Decided (Rasen) for the three languages; details Decided in M2.8 (2026-11-25, recommendations taken under Rasen's standing instruction; Rasen approves the M2.8 commit). Full rules and term list: `docs/design/localization.md` (contract, owner Rasen). **Narrowed by D-030:** content (CVs, postings) only needs English and French.
- **Choice:** the interface, the AI's explanations and the recommendations are available in English, French and Arabic, with Arabic right-to-left. CVs, repos and postings written in any of the three are read correctly.
- **Details:**
  - English is the source language and the fallback when a translation is missing.
  - On a first visit, use the browser's language if it is one of the three, otherwise English. Users can switch at any time; the choice is saved to their account.
  - Western digits (0–9) in all three languages.
  - The backend sends codes plus data; the frontend turns them into sentences. Agents write directly in the user's language. Quotes from evidence are never translated.
  - Technical names (Python, Docker, PostgreSQL) stay in Latin letters in all three languages.
  - French uses "vous". Arabic is Modern Standard Arabic and avoids assuming the user's gender (verbal nouns for actions, impersonal messages). *Why:* a career tool shown to employers reads better formal; MSA works across every Arabic-speaking country.
  - Assessment content is the one exception: English and French only (D-020).
- **Why:** local CVs and postings are often in French or Arabic. A skills platform that only reads and speaks English would miss much of the evidence and many of the users.
- **Risk:** small free LLMs are often much weaker in Arabic than in English. M2.1 measures this per language. If Arabic output is poor, options are: a larger free model for Arabic only, or generating in French/English with a clear note in the Arabic interface.

### D-013 · Where real participants' CVs and labels live
- **Status:** Decided (Rasen, 2026-11-23)
- **Choice:** only made-up profiles (and their labels) are committed, under `backend/eval/data/`. Real, consented CVs, their GitHub usernames and their labels live outside the repo in a private team folder, and each member copies them into `backend/eval/data/private/` (git-ignored). Evaluation results report made-up and real profiles separately, and committed results contain only scores, never text from real profiles.
- **Why:** the repo is public (D-002), and a GitHub username identifies its owner, so "anonymized" real data can't be committed safely.

### D-014 · "Assessed" in the MVP
- **Status:** Superseded by D-020 (2026-12-05). Was Decided (Rasen, 2026-11-23).
- **Choice:** the MVP builds no assessments. "Assessed" stays in the evidence model as a status, but nothing in the MVP produces it, and rules and agents must never output it (already a guardrail in M4.4 and M6.3).
- **Why:** the report's MVP list has no assessments, and building one is a feature of its own; keeping the status in the model leaves room to add it later without a contract change.
- **Later:** assessments are now planned in M11 (D-029). This entry stays in force until D-020 is Decided in M11.1, which supersedes it.

### D-015 · Login: token vs session cookie
- **Status:** Decided (2026-11-24, by Claude Code under Rasen's standing instruction to keep working and take the recommended option; **Rasen to confirm or overturn**).
- **Choice:** **a signed token (JWT) carried in an HttpOnly, SameSite=Lax cookie** (Secure in production). The token holds the user id and expires after `LOGIN_LIFETIME_HOURS` (24 h). There's no session table.
- **Why:** browser scripts can't read the cookie, so an XSS bug can't steal the login (the weak point of a token in a header). SameSite=Lax blocks cross-site form and fetch requests, which covers CSRF for our JSON API without extra tokens. No new table or migration. The frontend already calls the API on the same origin through the Vite proxy, so cookies just work.
- **Options considered:** (1) JWT in an `Authorization` header: simple API, but the frontend must store the token somewhere scripts can read; (2) server-side session in a cookie: logout can revoke at once, but needs a sessions table and a database lookup for each request; (3) **chosen**: JWT in a cookie, a mix of both.
- **Trade-off accepted:** logging out deletes the cookie, but a copied token stays valid until it expires. If revocation becomes necessary (e.g. "log out everywhere"), add a per-user token version later.
- **Libraries:** `pwdlib[argon2]` (argon2id password hashes) and `PyJWT` (tokens), the pair the current FastAPI docs use. *Rejected:* `passlib` (unmaintained) and `python-jose` (unmaintained).

### D-016 · Who reviews and merges
- **Status:** Decided (Rasen, 2026-11-23). Supersedes D-010's "every PR is approved by someone other than its author".
- **Choice:** Rasen's work (done with Claude Code) is committed and pushed straight to `main`, approved by Rasen. Teammates push their work to a branch and open a PR; Rasen reviews and merges it. In M0.5, `main` is protected for everyone except org admins (Rasen): teammates need a PR with 1 approval and green CI; Rasen can push directly.
- **Why:** Rasen is the only member with a Claude Code subscription and does the reviewing; waiting for approvals on Rasen's own work would only slow the team down.
- **Watch:** Rasen's pushes get no second reviewer, so CI (M0.5) is the only automatic check on them. Claude Code posts a short summary on the slice's issue when it pushes. (The earlier requirement that teammates be able to explain that code was removed by D-018.)

### D-017 · How much Claude Code does on its own for Rasen
- **Status:** Decided (Rasen, 2026-11-23)
- **Choice:** in Rasen's sessions, Claude Code picks any unblocked slice and starts work without waiting for a go-ahead. It stops to ask only for big or hard-to-reverse decisions (2 options + trade-offs + a recommendation), and records every answer here. Every smaller choice goes in the technical choices log, and every direct push gets a plain-language summary on its issue (D-016).
- **Delegation level:** always `Delegate`. Claude Code writes all the code; Rasen doesn't write code by hand. For slices touching agents, evidence or matching, the issue summary also walks through how the logic works, step by step.
- **Why:** keep the project moving, without it turning into a black box: Rasen must still understand and be able to explain everything, so the written record (this file, the technical choices log, issue summaries) is what keeps the project understandable.

### D-018 · Only Rasen's review gates teammates' work
- **Status:** Decided (Rasen, 2026-11-23). Supersedes D-010's "slices marked `contract` need the whole team's approval" and D-016's "teammates still need to be able to explain that code".
- **Choice:** the only thing a teammate's work has to pass is Rasen's PR review (plus green CI). There are no rules that anyone must be able to explain the code. Contracts (evidence model, schema, message format, API, language rules) are owned and approved by Rasen; they don't need the whole team's sign-off. The PR "Review guide" and Rasen's issue summaries stay, as the record of how things work, for whoever wants it.
- **Why:** this is a startup project: what matters is the product. Technical details are there to understand how it works underneath, not something every member has to master, and extra approvals only slow teammates down.

### D-019 · Database schema v1 conventions (contract)
- **Status:** Decided (Rasen, 2026-11-23). **Contract owner: Rasen.** Full write-up: `docs/design/schema.md`.
- **Choices** (all recommendations accepted):
  1. **Row ids are UUIDs.** Skills keep the readable text id from skills.csv (`postgresql`). *Why:* ids in URLs can't be guessed or counted, and they exist before saving, so agents can cite evidence ids. *Rejected:* integers (short, but guessable).
  2. **Fixed value lists are text columns with a CHECK**, listed once in `app/db/values.py`. *Why:* adding or removing a value is a simple migration. *Rejected:* PostgreSQL ENUM types (hard to change).
  3. **Mixed storage for sub-records:** education, experience and manual projects get their own tables; gaps and recommendations are JSON on `matches`; GitHub consent is a timestamp on `profiles`. *Why:* the first three are edited one at a time and a manual project is an evidence source, while gaps and recommendations are computed and read as a whole. *Rejected:* all tables (more migrations for data rewritten in one go); all JSON (no ids, no checks).
  4. **Skill names in three columns:** `name_en`, `name_fr`, `name_ar`. *Why:* matches the skills.csv plan and needs no join. *Rejected:* a translations table (any number of languages, but joins and easy-to-miss gaps).

### D-020 · Assessments (contract)
- **Amended by D-040 (2026-12-05):** self-service quizzes and practical tasks no longer produce `assessed`. Read D-040 first; the rules below about formats, timing and attempts still hold.
- **Status:** Decided by Claude Code on 2026-12-05 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it. Supersedes D-014. Full rules: `docs/design/assessments.md`.
- **Already set (Rasen, 2026-11-25):** assessment content is in English and French only, not Arabic. With the interface in Arabic, the student picks English or French for the assessment.
- **Question:** which assessment formats exist, which of them can produce `assessed` and which only add confidence, what passing means, attempt limits, expiry, and how honest the product is about unproctored tests.
- **Options considered:**
  1. **Chosen (A): two formats, a timed quiz and a practical task checked by tests, and both can produce `assessed`.** The screens always say which format and when ("Assessed · quiz · March 2027"). *For:* simple, a quiz is buildable without running anyone's code, so students can reach `assessed` early (M11.5 before M11.6), and it matches M11's demo. *Against:* an unsupervised quiz is weaker proof than working code; the format label and the plain-words warning make that visible instead of hiding it.
  2. *(B) Only a practical task gives `assessed`; a passed quiz is a claim-level link that only adds confidence.* *For:* `assessed` would mean "wrote working code". *Against:* nothing reaches `assessed` until code execution (D-021, M11.2 and M11.6) is built, which is the riskiest part of M11. It also needs a second evidence type, and a quiz pass would look the same as a CV line to the user.
  3. *(C) A quiz gives `assessed` only when the skill also has a supporting work link.* *For:* stronger meaning. *Against:* it mixes two kinds of proof in one rule, and the student can't tell what to do to get `assessed`.
- **The rules (details in assessments.md):** quiz: 6 random questions (2 easy, 2 medium, 2 hard), 9 minutes on the server's clock, pass at 5 of 6. Practical task: 7 days, every test green with the test files unchanged, resubmit freely within the window. A result that isn't a pass means waiting 24 hours; at most 3 quiz attempts (2 practical) per assessment in 30 days. **Results don't expire**; the date is always shown. Each finished attempt becomes `assessment` evidence (source: the assessment, so repeating the same quiz counts once for confidence). It's `supports` + `assessment_passed`, `weak` + `assessment_failed`, or `weak` + the new `assessment_incomplete`. It's judged from the result only, never by an agent, so a result that isn't a pass never lowers anything.
- **Honesty:** assessments are unsupervised. The product says, before every attempt and next to every assessed skill, that a pass shows the account holder completed it, not who did the work.
- **Consequences:** evidence-model.md updated (type row, `assessment_incomplete`, §4, guardrail 5). The code still refuses `assessed` everywhere (`status_rules.py`, `agents/evidence.py`, `services/matches.py`, with D-014 comments) until **M11.8** opens it for supporting assessment links only. `judge.py` needs `assessment_incomplete` from `location["incomplete"]` (M11.8). M11.4 adds the error codes `attempt_limit_reached`, `attempt_too_soon` and `assessment_expired`.

### D-021 · Where students' submitted code runs
- **Status:** Decided (Rasen, 2026-12-05), after the M11.2 spike.
- **Options compared:** (a) GitHub Actions in a repo the student creates from our template, with us reading only the result; (b) a locked-down container on our own host; (c) no code execution (quizzes only). Must cost $0 and never run untrusted code next to our secrets.
- **Choice: (a).** Students' code runs only on GitHub's machines. SkillGraph reads the result through the GitHub API and counts it only when the repo belongs to the student's profile account, every file except the solution is identical to the template (git blob hashes), and our workflow's run for the latest commit succeeded.
- **Why:** it's the only option where untrusted code never reaches our server; standard runners are free on public repos; it works on the free host (D-008), where (b) can't start containers. The spike showed GitHub's green tick alone can be faked by editing the tests, and that the file check catches it.
- **Details and limits:** `docs/spikes/code-execution.md` (what a student could fake and what M11.6 must add).

### D-022 · Where opportunities come from
- **Status:** Open — decided in M13.1.
- **Constraint:** only sources whose terms allow it (no scraping against terms, SPEC non-goal). Candidates: public job APIs, RSS feeds, partner employers, university career offices, direct employer submissions (M13.3).

### D-023 · Roles and organizations (contract)
- **Status:** Open — decided in M13.2. Replaces M7.1's "no admin role in the MVP" once Decided.
- **Question:** the roles (student, organization member, organization admin, platform admin), what each may do, and how an organization is created and verified. Used by M13–M16.

### D-024 · Email provider
- **Status:** Open — decided in M13.9.
- **Question:** a free email provider (sending limits, deliverability, sign-up requirements) or no email. Used for password reset and notification digests.

### D-025 · What recruiters may see (contract)
- **Status:** Open — decided in M14.1.
- **Question:** visibility levels, what is never shared (CV file, contact details before acceptance), how long profile views are logged, and what Algeria's personal data law (Law 18-07) requires.

### D-026 · Institution data (contract)
- **Status:** Open — decided in M15.1.
- **Question:** how students link to an institution (code + consent), what aggregates institutions see, and the minimum group size below which no figure is shown.

### D-027 · Free and premium plans
- **Status:** Open — decided in M16.1.
- **Question:** what the free and premium plans include, for students and for organizations; limits also protect the free LLM allowance.

### D-028 · How upgrades are paid for
- **Status:** Open — decided in M16.2, after checking current options.
- **Question:** which payment options actually work for a team in Algeria with no company yet; fallbacks are a provider's test mode for the demo or activation codes during pilots.

### D-029 · MVP plus full product
- **Status:** Decided (Rasen, 2026-11-25)
- **Choice:** the plan covers the whole product from the project report, not only the MVP. M11–M16 (assessments, more evidence sources, opportunities at scale, recruiter side, institutions, plans and polish) are full milestones, scheduled alongside M7–M10.
- **Guard:** nothing in M9 (evaluation) or M10 (deploy and demo) depends on M11–M16, so the graded work can't be held up by them.
- **Why:** working with a strong coding agent makes a larger scope realistic; the report describes these parts, and the startup case is stronger with them.

### D-030 · Content languages: English and French only
- **Status:** Decided (Rasen, 2026-11-25). Narrows D-012.
- **Choice:** Arabic is a small addition for the interface only: the interface text, the AI's explanations and the recommendations stay available in en, fr and ar, right-to-left included. CVs, repos and postings only need to work in English and French. No slice spends effort on Arabic CVs (skill extraction, Arabic eval profiles, Arabic postings).
- **Why:** Arabic isn't a professional language for this audience; their CVs and job postings are in French or English.
- **What already exists:** M3.5 was built before this decision and handles Arabic CVs (language `ar`, Arabic test files). That code stays: it's small, tested and costs nothing to keep. An Arabic CV still uploads and is tagged `ar`; nothing later has to support it.
- **Spec:** `docs/SPEC.md` updated to match (approved by Rasen, 2026-11-26).

### D-031 · Which fields beyond software, and how the skill list holds them
- **Status:** Open — decided in M17.1 (optional milestone, after the core project). Builds on D-032.
- **Question:** which non-software fields to add first (mathematics, biology, physics, chemistry, engineering, economics…; the list stays open, more fields can join later), and how one skill list holds any number of fields: a `field` column or a top-level area per field, new categories, a size limit per field, words whose meaning depends on the field. Where evidence for these fields comes from is a separate, later decision.

### D-032 · First version: software engineering only
- **Status:** Decided (Rasen, 2026-11-26)
- **Choice:** the primary, first version of SkillGraph (M0–M16) is for software engineering: its skill list, test profiles, postings, assessments and evaluation all cover software engineering. Mathematics, biology and other fields come in M17, an optional milestone after the core project.
- **Why:** one field done well gives a working product and a clean evaluation; a structure designed in M17.1 then lets other fields join one at a time.

### D-033 · Typed education and experience as evidence (contract)
- **Status:** Decided (Rasen, 2026-11-27). Extends the evidence model (D-006). **Contract owner: Rasen.** Raised by M4.10.
- **Question:** projects typed into the profile count as evidence (M4.10). Should typed education and experience entries count too?
- **Choice:**
  1. **Education counts only when a certificate backs it.** The user uploads a diploma or course certificate and links it to the education entry. The certificate is the evidence, with the existing type `certificate`: a claim type, so at most *claimed*, but it raises confidence. A typed education entry without a certificate is not evidence.
  2. **Typed experience counts exactly like CV experience** (option B, chosen 2026-11-27 over "not evidence" and "claim only"). It uses the same evidence type, `cv_experience`, with a location saying it was typed in the app. A concrete description ("built a REST API with FastAPI") is work evidence; a vague one ("familiar with Docker") is a claim. One entry gives at most medium confidence, like one CV entry. An internship or work certificate (*attestation de stage*), once certificate upload exists, is `certificate` evidence and raises confidence.
- **Why:** education: anyone can type a degree, so a certificate is what can be checked. Experience: code written for an employer is almost never public (the company owns it, private repos, confidentiality agreements), so asking for repos would leave most real work experience unbacked. A CV's experience section already counts as work (D-006, choice 3); the same words typed into the app shouldn't count for less. The first proposal, "experience is backed only by repos and projects", was dropped for these reasons.
- **Consequences:** M4.11 reads typed experience as evidence, like M4.10 did for projects. It needs a source kind for a typed experience entry, which is a schema change for that slice to propose. M12.2 accepts certificates for education entries and for experience entries. CV sections are unchanged.

### D-038 · What the three-system evaluation compares
- **Status:** Decided by Claude Code on 2026-12-01 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it; M9.2's numbers depend on it.
- **Question:** M9.1 runs Systems A, B and C on the same test data. Which inputs does each job get, and how is "matching precision@k" scored when only 57 of the 561 profile × posting pairs are labeled?
- **Choices:**
  1. **Matching starts from the same profile for every system: System A's (the rules, with each skill's evidence).** Not each system's own profile. *Why:* System B has no profile job (2), and feeding C its own profile would mix the profile job's errors into the matching numbers. The matching numbers then compare the "Find internships" job alone, as `eval.match` already does (M7.3, M7.5). *Rejected:* end-to-end (C's profile into C's matching): closer to the app, but B and C would no longer start from the same thing.
  2. **System B has no extraction numbers.** It does only the "Find internships" job (D-037); in the app, a B run reads the profile System C's agents built, so B's extraction *is* C's. The table says so instead of running the same agents twice. *Rejected:* a new single-agent profile builder (a new agent and prompt: its own slice, not an evaluation task).
  3. **Each profile is ranked against its own labeled postings only (3 or 4), with the rules' reading of each posting as the starting requirements.** *Why:* every ranked posting then has a label. Ranking all 33 would mostly rank unlabeled postings, and "unknown" can't be scored. *Rejected:* label all 561 pairs (labels are protected ground truth, and it's a labeling task, not M9.1); score only the labeled ones among the top k (a system could score well by ranking unlabeled postings first).
  4. **Precision@1 and precision@2 are the headline ranking numbers**, plus "strong precision" (of the ranked postings called `strong`, the share relevant). *Why:* most profiles have 3 labeled postings and every system reports 3 matches, so precision@3 would be the same for every system that finishes. A missing place (a run that stopped) counts as a miss.
  5. **Arabic rows say why they're empty.** There are no Arabic CVs or postings (D-030), so "broken down by English, French and Arabic" gives English and French numbers and an Arabic row explaining the gap.
- **Consequences:** the matching numbers don't show how errors in C's profile carry into its matches. Precision@k over 3–4 candidates is a coarse number (17 profiles, 1 or 2 places each), so M9.2's spread across runs matters. System A's high scores partly reflect that the same author wrote the rules and the labels (D-036); M9.4 must say so.
- **Where:** `backend/eval/ranking.py`, `backend/eval/scoring.py`, `backend/eval/run.py`.

### D-037 · How System B (one agent) does the same job as System C
- **Withdrawn by D-041 (2026-12-06):** System B was deleted. The rest of this entry is the record of what it was.
- **Status:** Decided by Claude Code on 2026-12-01 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it; M9's numbers depend on it.
- **Question:** what "one agent with all the tools does the same job, with the same output format and the same limits" (M8.5) means in practice, so that the B-versus-C comparison measures the multi-agent design and nothing else.
- **Options considered:**
  1. *One agent, one conversation for the whole run, finding what it needs through the read tools* (`get_profile`, `get_evidence`, `get_opportunity`). The classic "single agent with tools". But System C's agents use no tools (they get everything in their context), `get_opportunity` mixes System A's and System C's requirements, and the tools need a database, so the evaluation couldn't run it on the labeled pairs. A test of tool use rather than of splitting the work.
  2. *The same plan as C, with every step sent to one generalist agent.* Almost no difference from C: it would measure prompt specialization, not one agent versus several.
  3. **Chosen: one agent call per shortlisted posting doing all four jobs in one answer** (read the requirements, re-check the weak evidence, match and explain, suggest next steps), with the same instructions (the four specialists' prompts, unchanged, after a short header), the same information (the union of what the four specialists get), and the same checks applied to each part of the answer.
- **Why 3:** it differs from C exactly where the project's question is. One context and one answer instead of four focused ones; 1 call per posting instead of up to 7; no hand-off between steps, so no re-check before the match and no separate check of the requirements before the gaps. Everything else is shared: rules ranking, guardrails, gap analysis, fallbacks, report shape, run limits (80 calls, 600k tokens, 900 s), retries, run log.
- **Known differences, on purpose:** B's shortlist comes from the rules' reading of every posting (it never uses C's reading). C reads 5 postings and picks 3; B can't read before choosing without extra calls. B's requirements aren't saved (it reads them again in its one answer).
- **First live try** (qwen2.5:7b, 2026-12-01): one call took 173 s for ~12k tokens in and 1.35k out, against ~5–30 s for C's calls. The next posting's answer was invalid twice (~7 min per attempt, repair included), and the run stopped on the 900 s limit with no report. C's runs for the same user took ~70 s. This is an early data point for M9, not a result.
- **Where:** `backend/app/agents/single.py`, `backend/app/services/single_agent_workflow.py`, `docs/design/prompts/single_agent.prompt.txt`.

### D-036 · The evaluation's correct answers are written by Claude Code
- **Status:** Decided (Rasen, 2026-11-29). Changes M1.6, which asked for two people per profile.
- **Choice:** Claude Code writes the labels (each skill and its correct status and confidence) for the made-up test profiles, following `docs/design/evidence-model.md`, with a one-line reason per label. It writes them from the evidence model alone, before running any system on the profiles. No second labeler and no agreement rate.
- **Why:** Rasen's call: the model is capable enough to label carefully, and it saves the team the double labeling.
- **Options considered:** two people per profile, as M1.6 first said (most trustworthy, most work); Claude drafts and a person checks every profile, plus a second person on a few to measure agreement (recommended by Claude Code, medium work).
- **Consequences:** the same author wrote the rules baseline (System A), the agent prompts and the labels, so the labels share that author's reading of the evidence model. The evaluation write-up (M9.4) must say so. The per-label reasons let anyone spot-check them. Real participants' labels, if any, still stay out of the repo (D-013).

### D-035 · Background runs: a thread pool inside the API process
- **Status:** Decided (2026-11-28, in M5.7, by recommendation under Rasen's autonomous mode; Rasen can reverse it).
- **Question:** a workflow can take minutes with a free LLM. Where does it run while the request that started it returns at once?
- **Choice:** a small pool of worker threads (`concurrent.futures.ThreadPoolExecutor`, Python's standard library) inside the FastAPI process. Starting a run saves an `agent_runs` row (`running`) and hands the work to the pool; each finished step is saved as it happens, so `GET /runs/{id}` shows progress. At most one running run per user, enforced by the database.
- **Why:** $0, no new library and no extra process to deploy or explain. The agent runtime is synchronous, so threads fit it as is, and waiting on the LLM leaves the CPU free. With one run per user and a demo-sized user base, a few threads are plenty.
- **Options considered:** a separate worker process with a job queue (e.g. RQ on Redis, or a Postgres-backed queue): survives API restarts and scales to several servers, but adds a library, a process (and for RQ a Redis service) to run and explain, for load we won't have. FastAPI's `BackgroundTasks`: same process, but tied to the request lifecycle and no shared way to track or limit runs.
- **Consequences:** a run dies if the API process restarts (deploy, crash, `--reload` in dev); on startup, runs still marked `running` are marked `failed` with stop reason `interrupted`, so nothing stays "running" forever. Run the API as **one process** (one uvicorn worker): with several, one process starting up would mark another's live runs as interrupted. Revisit if the app ever needs several servers.

### D-034 · LLM providers: Gemini first, Ollama as fallback
- **Status:** Decided (Rasen, 2026-11-28). Supersedes the choice in D-005; D-005's measurements and model-agnostic rule still apply.
- **Choice:** the app calls **Google's Gemini API** (free tier, `gemini-3.8-flash` today) first. When Gemini fails (daily quota used up, rate limit, "high demand", timeout), the same request goes to **a local model through Ollama** (`qwen2.5:7b` today). Provider order and models come from config, so either can be swapped without code changes.
- **Why:** Gemini judged evidence best in the M2.1 spike (100% on the calls it answered, vs 79% for qwen), but its free tier allows about 20 requests a day and is often busy. Ollama never runs out, so the app keeps working when Gemini doesn't. Rasen accepts the Gemini free tier's terms for this project.
- **Options considered:** Ollama only (D-005's first choice: always available, but judges worse); Groq (no key yet; can be added to the list later); Anthropic API (no free tier, only a small one-time credit); a Claude subscription through `claude -p` (Anthropic's terms allow it only for personal use on one's own machine, it uses up the same limits as Claude Code, and it can't run from a server, so not feasible).
- **Consequences:**
  - **M2.2** builds a fallback list behind the provider interface: an ordered list of providers, each with its own key, timeout and retries; the switch to the next one happens only on errors that mean "this provider can't answer now", never on a bad answer. Every call records which provider and model answered. Cassettes include provider and model in their key.
  - **Eval runs never fall back.** Each run names one provider and model and stops if it fails, so results stay comparable. With Gemini's ~20 requests a day, full eval runs use Ollama unless Gemini runs are spread over several days with record/replay.
  - **Data:** with Gemini first, CV text leaves the machine. The sign-up privacy notice (T-125) must name Google as the AI service.

### D-039 · How the interface is styled
- **Status:** Decided (2026-12-04, Claude Code in autonomous mode, by recommendation; Rasen may overturn). Raised by M10.7.
- **Options:** (A) **plain CSS with design tokens**: CSS custom properties for colours, type and spacing, element defaults, and a few shared classes; no new dependency. (B) **a utility-CSS framework** (Tailwind CSS): fast to style, but a build step, long class lists in every component, and its left/right utilities need care for Arabic. (C) **a component library** (e.g. MUI): ready-made widgets, but a large dependency, its own look to override, and right-to-left needs extra setup.
- **Choice:** A.
- **Why:** $0 and nothing to install; logical properties make Arabic mirror by themselves (already the rule, `docs/design/localization.md`); teammates who paste files into a chatbot see ordinary CSS and class names; the app has about a dozen screens, which a small set of tokens and classes covers.
- **Consequences:** colours, type and spacing live only in `frontend/src/styles/tokens.css`; screens use the shared classes (`components.css`) and add page rules only for layout. A test checks every text colour's contrast (WCAG AA) and that no stylesheet uses left/right.

---

### D-041 · No single-agent system: SkillGraph is a product, not a comparison
- **Status:** Decided (Rasen, 2026-12-06). Withdraws D-037; changes D-038's scope.
- **Decision:** the single-agent version (System B, M8.5) is removed: its agent, workflow, prompt, `POST /runs` workflow `find_internships_single`, evaluation system `single`, tests, interface labels, and the `single_agent` value in the database (its rows deleted by a migration). SkillGraph keeps the multi-agent system, with the fixed rules as the quick first pass and the fallback when an agent fails.
- **Why:** SkillGraph is a product, not a thesis. Comparing one agent with several was a research question the product doesn't need.
- **What stays:** the evaluation harness, now for the rules (`baseline`) and the agents (`multi`, `agents`), as a quality check. Past results in `backend/eval/results/` and `docs/evaluation.md` still show System B's numbers from before this decision. `docs/PROJECT_REPORT.md` (the original project report) is unchanged.

### D-040 · Self-service assessments are practice; a person confirms `assessed` (contract, amends D-020)
- **Status:** Decided (Rasen, 2026-12-05). Amends D-020: the formats, timing, attempt limits and grading of D-020 still hold; what a result *means* changes.
- **Why it came up:** an unsupervised quiz can be answered by a chatbot in seconds, and questions spread online. Neither a time limit nor a bigger question bank stops a chatbot. D-020 let such a quiz produce `assessed`, the strongest status, which then meant little.
- **Options considered:**
  1. *Keep D-020 (self-service quizzes give `assessed`).* *For:* students reach `assessed` alone, today. *Against:* the strongest status could be earned by pasting questions into a chatbot.
  2. **Chosen: self-service results are practice evidence at claim level; only a person from a verified organization (an employer or a university) can confirm a skill as `assessed`.** SkillGraph gives that person access to the assessments (questions, tasks and their answer keys) and, when the student agrees, to the student's attempts. **How they check is up to them** (a live session, questions about the answers, their own tools). *For:* `assessed` then means a person checked. *Against:* nobody reaches `assessed` until organization accounts exist (M13, D-023), and what recruiters may see is still open (D-025).
- **What changes:**
  - A finished self-service attempt becomes evidence of the new type **`self_test`**, a **claim** type: a pass is `supports` (`self_test_passed`) and can make a skill **claimed** and add one to its confidence, like a CV skills list. A result that isn't a pass is `weak` (`self_test_not_passed` / `self_test_incomplete`) and never lowers anything. Judged from the result only, never by an agent (M11.8).
  - Shown as **"Self-tested"** (with the format and date), never "Assessed".
  - The `assessment` evidence type is kept for a **person's confirmation**, the only way to `assessed`. The code keeps refusing `assessed` until that confirmation is built (new slice M11.12, after M13.2 and M14.1).
- **Where:** `docs/design/assessments.md` and `docs/design/evidence-model.md` updated; M11.8 and M11.10 reworded, M11.12 added in `docs/MILESTONES.md`.

## Technical choices log

The smaller choices made while building, so nobody has to guess why the code looks the way it does. If you're wondering "why is it done like this?", look here first.

**How to read it.** Entries are grouped by the slice that made them, oldest first. Each one has:
- a title that states the choice in one line,
- **What**: what was done, in plain words,
- **Why**: the reason,
- **Where**: the file or setting to look at,
- sometimes **Watch out**: a limitation or a step you may need to take.

Code comments cite entries by number (e.g. "T-033"), so numbers never change. To change a choice, add a new entry and mark the old one "Replaced by T-0xx".

**Adding an entry** (every slice does this when it finishes): copy the format below, use the next free number, and put it under a heading for your slice.

```
#### T-0xx · <the choice, in one line>
- **What:** ...
- **Why:** ...
- **Where:** `path/to/file`
```

---

### M0.1 · Repo and board setup

#### T-001 · Milestones have no due dates
- **What:** GitHub milestones were created without dates. The week ranges in MILESTONES.md are targets only.
- **Why:** every slice gets done eventually.
- **Where:** GitHub milestones (setup ran without `--start-date`).

#### T-002 · There is one project board, made by hand
- **What:** the org board "SkillGraph" (#1) was created by hand. `github_setup.py` finds it by its exact title instead of creating a new one, and saves its number and ID in `scripts/github_project.json`. The board is private to the org; members have Write access.
- **Why:** the `status` command needs to know which board to update.
- **Where:** `scripts/github_project.json`.

#### T-003 · Every org member can push to the repo
- **What:** the org's default repository permission is `write`.
- **Why:** new members can push branches and assign issues without a separate invite. `main` is protected separately (D-016, T-032).
- **Where:** GitHub org settings.

#### T-004 · The setup script reads `gh` output as UTF-8
- **What:** `GH.run` decodes `gh` output as UTF-8.
- **Why:** on Windows, Python read it as cp1252, which garbled the `·` in titles. The "already exists" checks then failed, and the script tried to create milestones twice.
- **Where:** `GH.run` in `scripts/github_setup.py`. (The printing side is T-027.)

#### T-005 · Org admins can push to `main` without a PR
- **What:** the `main` ruleset lists org admins as allowed to bypass it.
- **Why:** Rasen pushes to `main` directly (D-016); everyone else needs a PR.
- **Where:** `bypass_actors` in `cmd_protect`, `scripts/github_setup.py`. Confirmed working in M0.5 (T-032).

### M0.2 · Backend skeleton

#### T-006 · The backend is an app, not a library
- **What:** `package = false` in `pyproject.toml`. Python is pinned to 3.12 (`requires-python`, `.python-version`).
- **Why:** uv installs the dependencies but doesn't try to build or publish `backend` as a package. 3.12 matches D-004.
- **Where:** `backend/pyproject.toml`.

#### T-007 · All settings come from one `.env` file in the repo root
- **What:** the backend reads the same root `.env` as Docker Compose and the frontend, wherever the server is started from. Unknown settings are ignored (`extra="ignore"`). Settings are read once and reused (`get_settings()`).
- **Why:** one place to configure everything, and other tools' settings in the same file don't crash the backend.
- **Where:** `backend/app/config.py`.

#### T-008 · `APP_ENV` only accepts `dev`, `test` or `prod`
- **What:** any other value stops the app at startup.
- **Why:** a typo fails loudly instead of silently running with the wrong setup.
- **Where:** `Settings.app_env` in `backend/app/config.py`.

#### T-009 · Backend code checks: ruff and strict mypy
- **What:** ruff checks style, likely bugs, import order, modern syntax, naming and simplifications (rule sets E, W, F, I, B, UP, N, SIM), with lines up to 100 characters, and also formats the code. mypy checks types in strict mode (with the pydantic plugin) on `app/` only; tests are not type-checked.
- **Why:** catches mistakes before review, and gives everyone one code style.
- **Where:** `[tool.ruff]` and `[tool.mypy]` in `backend/pyproject.toml`.

#### T-010 · The backend test client uses `httpx`
- **What:** tests call the API through `httpx`, even though Starlette prints a deprecation warning suggesting a newer package.
- **Why:** the suggested replacement wasn't verified yet.
- **Where:** dev dependencies in `backend/pyproject.toml`.
- **Watch out:** revisit when the warning becomes an error.

### M0.3 · Database and migrations

#### T-011 · The PostgreSQL driver is psycopg 3
- **What:** database URLs start with `postgresql+psycopg://`.
- **Why:** it's the current driver, and it ships prebuilt (no compiler needed on Windows).
- **Where:** `backend/pyproject.toml`, `.env.example`.

#### T-012 · Tests use their own database, in the same container
- **What:** `skillgraph_test` sits next to `skillgraph` and is created by `docker/postgres/init/01-create-test-database.sh` the first time the database volume is created. The settings refuse to start if `TEST_DATABASE_URL` equals `DATABASE_URL`.
- **Why:** tests can never run on (or wipe) development data.
- **Where:** `docker-compose.yml`, `backend/app/config.py`.
- **Watch out:** if your database volume is older than this script, run `docker compose down -v` once. This deletes your local data.

#### T-013 · Tests build the database with the real migrations and undo every test
- **What:** before the tests, the test database is brought up to date with `alembic upgrade head`. Each test runs inside a transaction that is rolled back afterwards; "savepoint" mode means even a `commit()` in the code under test is undone.
- **Why:** every test run also tests the migrations, and tests never see each other's data.
- **Where:** `backend/tests/conftest.py`.

#### T-014 · `/health` returns codes, not sentences
- **What:** `{"status": "ok", "database": "ok"}` with HTTP 200, or `{"status": "error", "database": "unreachable"}` with HTTP 503.
- **Why:** hosting and CI checks can see a broken database, and the frontend turns codes into text in the user's language.
- **Where:** `backend/app/main.py`.

#### T-015 · Endpoints get a database session by asking for `DbSession`
- **What:** an endpoint parameter `session: DbSession` gives it a session that is always closed after the request.
- **Why:** one pattern for every endpoint, and tests can swap in the test database. This is FastAPI's recommended `Annotated` style.
- **Where:** `backend/app/db/session.py`.

#### T-016 · How migrations are set up
- **What:** migrations live in `backend/migrations/versions/`, named date-first (`2026_11_23-<id>_<name>.py`). ruff fixes and formats each newly generated migration. The database URL comes from the settings (or the tests), not from `alembic.ini`.
- **Why:** files list in order, generated files pass the checks, and there is one source for the URL.
- **Where:** `backend/alembic.ini`, `backend/migrations/env.py`.

#### T-017 · Shell scripts keep Unix line endings
- **What:** `.gitattributes` forces LF line endings for shell scripts.
- **Why:** Git on Windows can convert them to CRLF, which breaks scripts run inside Linux containers.
- **Where:** `.gitattributes`.

#### T-018 · The local database login is `skillgraph` / `skillgraph`
- **What:** the same development defaults appear in the code, Compose and `.env.example`.
- **Why:** it's for local use only, so it isn't a secret, and setup works out of the box.
- **Where:** `docker-compose.yml`, `backend/app/config.py`.
- **Watch out:** any hosted database (M10.1) must use its own password, set through the environment.

### M0.4 · Frontend skeleton

#### T-019 · Frontend files were written by hand, not generated
- **What:** the same tools as Vite's React + TypeScript template, without its demo files (logos, counter, CSS).
- **Why:** every file in `frontend/` is used and explained.
- **Where:** `frontend/`.

#### T-020 · Frontend checks: ESLint, strict TypeScript, Vitest
- **What:**
  - `npm run lint` runs ESLint with the recommended JavaScript, TypeScript and React-hooks rules.
  - `npm run check` runs `tsc --noEmit` in strict mode, plus `noUncheckedIndexedAccess`: reading `list[i]` may give `undefined`, so you must handle that case.
  - `npm test` runs Vitest with jsdom (a fake browser in Node) and React Testing Library.
- **Why:** the same safety net as the backend (T-009).
- **Where:** `frontend/eslint.config.js`, `frontend/tsconfig.json`, `frontend/vite.config.ts`.

#### T-021 · jsdom is pinned to version 26
- **What:** the test browser jsdom stays on version 26.
- **Why:** jsdom 27 needs Node 22.12 or newer and failed on Node 22.11 (`ERR_REQUIRE_ESM`). Version 26 works on every current Node LTS.
- **Where:** `frontend/package.json`.
- **Watch out:** can be raised once everyone has Node ≥ 22.12.

#### T-022 · The browser calls `/api/...`, and Vite forwards it to the backend
- **What:** in development, a call to `/api/health` on the Vite server (port 5173) is sent to `BACKEND_URL` (default `http://localhost:8000`) with `/api` removed. The API client puts `VITE_API_BASE_URL` (default `/api`) in front of every call.
- **Why:** to the browser it's the same address as the page, so the backend needs no CORS setup. For a hosted demo (M10.1), `VITE_API_BASE_URL` can point at the backend's real address.
- **Where:** `frontend/vite.config.ts`, `frontend/src/api/client.ts`, `.env.example`.
- **Watch out:** if your `.env` was copied before M0.4, set `VITE_API_BASE_URL=/api` and add `BACKEND_URL`.

#### T-023 · The frontend reads the same root `.env` as the backend
- **What:** `envDir: ".."` in the Vite config. Only variables starting with `VITE_` reach the browser; `BACKEND_URL` is used by `vite.config.ts` only.
- **Why:** one configuration file for everything (like T-007), without leaking server settings to the browser.
- **Where:** `frontend/vite.config.ts`.

#### T-024 · Every backend call goes through `src/api/client.ts`
- **What:** one function per endpoint, each with a typed result. If the backend can't be reached, or answers with an unexpected shape, it throws `BackendUnreachableError`. A 503 from `/health` is a valid answer ("database down"), not an error.
- **Why:** pages never deal with raw HTTP, and there's one place to change how calls work.
- **Where:** `frontend/src/api/client.ts`.

#### T-025 · How a page is built
- **What:** each page is `src/pages/<Name>Page.tsx`, with its test next to it as `<Name>Page.test.tsx`. It calls the API client in a `useEffect`, cancels the call if the page closes, and keeps the outcome in one state value. Tests check a `data-state` attribute instead of the visible text.
- **Why:** one pattern to copy for every page, and tests keep passing when the text is translated.
- **Where:** `frontend/src/pages/HealthPage.tsx` (the example to copy).

#### T-026 · Health page text was English-only (temporary)
- **What:** the four messages lived in one `LABELS` object marked TEMPORARY.
- **Why:** translations didn't exist until M0.7.
- **Where:** `frontend/src/pages/HealthPage.tsx`.
- **Replaced by T-041.**

#### T-027 · The setup script always prints UTF-8
- **What:** `main()` switches the script's output to UTF-8.
- **Why:** a Windows console uses cp1252, which has no `→`, so `status` and `invite` crashed after finishing their work and reported a failure. (The reading side is T-004.)
- **Where:** `main` in `scripts/github_setup.py`.

### M0.5 · CI and branch protection

#### T-028 · CI is one workflow with two jobs, `backend` and `frontend`
- **What:** both jobs run the same commands as CLAUDE.md "Commands", on every pull request and every push to `main`. A newer push to the same branch cancels the older run.
- **Why:** CI checks exactly what you check locally. The job names are the check names the `main` ruleset requires.
- **Where:** `.github/workflows/ci.yml`.
- **Watch out:** renaming a job means updating the ruleset's required checks (see T-032).

#### T-029 · CI's database only has the test database
- **What:** CI's PostgreSQL service is created with `POSTGRES_DB=skillgraph_test`, and `TEST_DATABASE_URL` points at it.
- **Why:** tests never use `DATABASE_URL` (T-012), so CI needs no development database. Locally, `docker/postgres/init` still creates both.
- **Where:** `services.db` in `.github/workflows/ci.yml`.

#### T-030 · CI installs exactly what the lock files say
- **What:** `uv sync --locked` and `npm ci` fail if `uv.lock` or `package-lock.json` is out of date, instead of quietly updating it. Both download caches are keyed on those lock files.
- **Why:** CI tests the same versions everyone has locally, and a forgotten lock-file update is caught.
- **Where:** `.github/workflows/ci.yml`.

#### T-031 · Pinned GitHub Action versions
- **What:** `checkout@v7`, `setup-node@v7`, `setup-uv@v10.4.0`, the latest releases on 2026-11-23.
- **Why:** setup-uv has no moving `v10` tag (the first run failed with "unable to find version v10"), so it's pinned to an exact release.
- **Where:** `.github/workflows/ci.yml`.

#### T-032 · `main` is protected by the ruleset `protect-main` (id 27911752)
- **What:** created with `python scripts/github_setup.py protect --check backend --check frontend`. It requires a PR with 1 approval and green `backend` and `frontend` checks, and blocks force-pushes and deletion. Org admins bypass it (D-016, T-005).
- **Why:** teammates' work is reviewed and tested before it reaches `main`.
- **Where:** GitHub repo Settings → Rules (made by `cmd_protect` in `scripts/github_setup.py`).
- **Watch out:** running `protect` again would create a second ruleset. Edit the existing one in Settings → Rules instead.

### M0.7 · Three languages in the frontend

#### T-033 · Translation library: i18next + react-i18next + i18next-browser-languagedetector
- **What:** Rasen chose this in M0.7, over react-intl.
- **Why:** it's the most widely used and has the most examples (which helps chatbot-assisted work). It keeps texts in plain JSON, falls back to English when a text is missing, and has a ready-made plugin to detect and remember the language.
- **Where:** `frontend/src/i18n/index.ts`.

#### T-034 · How the interface language is chosen
- **What:** first the language saved in this browser (localStorage `skillgraph.language`), then the browser's language reduced to its first part (`fr-CA` → `fr`), then English. Every change is saved.
- **Why:** follows D-012. Saving it to the user's account comes once accounts exist (M3).
- **Where:** `createI18n` in `frontend/src/i18n/index.ts`.

#### T-035 · One translation setup for the app, fresh ones for tests
- **What:** `createI18n()` builds a new i18next instance. Only the app's own instance (`connectToPage: true`) connects to React and keeps `<html lang dir>` in sync. Setup is synchronous (`initAsync: false`, texts bundled into the app).
- **Why:** tests can make throwaway instances without affecting the page. Synchronous because Vite's default build target doesn't allow top-level `await`.
- **Where:** `frontend/src/i18n/index.ts`.

#### T-036 · A missing or extra translation fails `npm run check`
- **What:** `fr.json` and `ar.json` must have the same keys as `en.json` (and the other way round), and TypeScript names the missing or extra key. Keys used in code are typed too, so a typo like `t("app.nmae")` fails the check.
- **Why:** no text can be forgotten in one language, and no separate script is needed.
- **Where:** `frontend/src/i18n/resources.ts`, `frontend/src/i18n/i18next.d.ts`, `resolveJsonModule` in `tsconfig.json`.

#### T-037 · How translation keys are named
- **What:** `<page or area>.<thing>` (`health.ok`, `language.label`), nested in the JSON files. A page whose state names match its keys can use `` t(`health.${state}`) ``. Language names in the switcher are written in their own language ("Français") and live in `languages.ts`, not the locale files.
- **Why:** keys are easy to find, and language names are the same in every language.
- **Where:** `frontend/src/locales/*.json`, `frontend/src/i18n/languages.ts`.

#### T-038 · Fonts: Noto Sans + Noto Sans Arabic, self-hosted
- **What:** Rasen chose this in M0.7, over system fonts. Installed through @fontsource, weights 400 and 700. Noto Sans comes first, and Arabic letters fall through to Noto Sans Arabic. Form controls use `font: inherit`, so the language switcher gets Noto too.
- **Why:** the browser downloads only the parts of the font a page uses, and no request goes to Google's servers.
- **Where:** `frontend/src/main.tsx`, `frontend/src/index.css`.

#### T-039 · Numbers and dates go through `formatNumber` and `formatDate`
- **What:** both use `Intl` with the locale `<lang>-u-nu-latn`. Dates default to `dateStyle: "long"`.
- **Why:** digits are always 0–9, in Arabic too (D-012).
- **Where:** `frontend/src/i18n/format.ts`.

#### T-040 · Each test starts in English
- **What:** `src/test/setup.ts` (Vitest `setupFiles`) starts translations the way the app does. After each test it switches back to English and clears localStorage.
- **Why:** one test changing the language can't break the next one.
- **Where:** `frontend/src/test/setup.ts`, `frontend/vite.config.ts`.

#### T-041 · The health page is translated (replaces T-026)
- **What:** its texts are the keys `health.<state>`. The app frame (`App.tsx`) holds the header with the language switcher.
- **Why:** removes the T-026 workaround.
- **Where:** `frontend/src/pages/HealthPage.tsx`, `frontend/src/App.tsx`.
- **Watch out:** the fr/ar texts are first drafts; a native speaker checks them in M2.8.

### M2.3 · Evidence model

These fill in details D-006 left open. They are part of the contract in `docs/design/evidence-model.md`; changing one needs the owner (Rasen).

#### T-043 · A repo language counts as work at 10 % or more
- **What:** a `repo_language` link can only be `supports` if the language is ≥ 10 % of the repo's bytes (GitHub's share), the repo is owned by the person's GitHub username, and it isn't a fork.
- **Why:** D-006 asked for "a share threshold" without a number. 10 % drops incidental files (a build script, a bit of CSS) but keeps real second languages.
- **Where:** `docs/design/evidence-model.md` §3.2, §9.6.
- **Watch out:** a guess, not measured. Revisit after M1.6 labels if it disagrees with labelers.

#### T-044 · Forked or not-owned repos never support a skill
- **What:** the owned-and-not-a-fork condition applies to `repo_code` too, not only `repo_language`.
- **Why:** code in someone else's project isn't the person's work.
- **Where:** evidence model §3.2, §9.4.

#### T-045 · Dependency, README and education links are always weak
- **What:** `repo_dependency`, `repo_readme` and `cv_education` never raise status or confidence; a validator rejects `supports` on them.
- **Why:** D-006 says they aren't enough for demonstrated, and its worked example keeps PostgreSQL at medium despite `psycopg` in `requirements.txt`. Making them always weak is the reading that matches the example and is simplest to check.
- **Where:** evidence model §2, §3.2, §7.

#### T-046 · A vague mention in a CV job or project is claimed · low
- **What:** a `cv_experience` / `cv_project` link marked `weak` (and not inferred) still makes the skill claimed, but adds nothing to confidence.
- **Why:** D-006 choice 3 says "familiar with Docker" stays claimed; choice 5 says weak evidence gives low confidence. This satisfies both.
- **Where:** evidence model §4, §5, §9.3.

#### T-047 · "Independent" means a different (source, type) pair
- **What:** confidence counts supporting links once per distinct (source, type). So a CV skills list plus a concrete CV project is high, even from one CV.
- **Why:** this follows D-006 choice 5 ("different sources or different types") literally.
- **Where:** evidence model §5, §9.2.
- **Watch out:** a CV alone can reach demonstrated · high. If that turns out to be too generous, change it to "different sources" only.

#### T-048 · Links carry a reason code from a fixed starting list
- **What:** each link has a code such as `concrete_work`, `forked_repo`, `inferred_from_related`. M4.4 and M6.3 may add codes but never reuse one with a new meaning.
- **Why:** the backend returns codes, not sentences (three languages); the UI translates them.
- **Where:** evidence model §3.4.

### M2.4 · Database schema v1

#### T-049 · Every constraint has a predictable name
- **What:** `Base.metadata` has a naming convention, so names look like `ck_evidence_type`, `uq_users_email`, `fk_<table>_<columns>_<target>`.
- **Why:** later migrations can drop or change a constraint by name without looking it up in the database.
- **Where:** `backend/app/db/base.py`.

#### T-050 · Models: one file per area; allowed values in one list
- **What:** `app/db/models/{users,sources,skills,user_skills,opportunities,agent_runs}.py`, all re-exported from `app/db/models/__init__.py`. The allowed values are `Literal` types in `app/db/values.py`; `one_of("status", Status)` turns one into a CHECK. Shared column types (`uuid_pk`, `created_at`, `user_ref`) are in `app/db/models/_columns.py`.
- **Why:** small files for chatbot-pasting; pydantic models can reuse the same `Literal` types later, so the lists can't drift apart.
- **Where:** `backend/app/db/`.
- **Watch out:** autogenerate doesn't notice a changed CHECK list. Write those migration lines by hand (see `docs/design/schema.md`).

#### T-051 · A link can only join a skill and evidence of the same user
- **What:** `user_skill_evidence` stores `user_id` and uses it in both foreign keys (to `user_skills (id, user_id)` and `evidence (id, user_id)`).
- **Why:** a bug in an agent or service can never make one person's profile cite another person's CV. The database refuses.
- **Where:** `backend/app/db/models/user_skills.py`.

#### T-052 · The 300-character quote limit is enforced by the database
- **What:** `CHECK (char_length(quote) <= 300)`. Code that cuts quotes must fit the `…` inside the 300.
- **Why:** turns the evidence model's "~300" into one exact number everyone can test against.
- **Where:** `backend/app/db/models/sources.py` (`QUOTE_MAX_CHARS`).

#### T-053 · A manual project's source points to the project, not the other way round
- **What:** `sources.manual_project_id` (unique, ON DELETE CASCADE), required exactly when `kind = 'manual_project'`.
- **Why:** deleting a project then also deletes its source and evidence, and every evidence record still has a normal `source_id`.
- **Where:** `backend/app/db/models/sources.py`.

#### T-054 · Deletes rely on the database, and there are no ORM relationships yet
- **What:** every personal table cascades from `users` in PostgreSQL. Models declare no `relationship()`s yet.
- **Why:** deleting the account works the same from SQL, the ORM or an admin tool. Relationships get added when a slice needs them.
- **Where:** all models.
- **Watch out:** when adding a `relationship()` to a parent, use `passive_deletes=True`, or SQLAlchemy may try to set children's foreign keys to NULL instead of letting the database delete them.

#### T-055 · Deleting a skill is refused while it's used; deleting a run keeps its results
- **What:** `user_skills.skill_id` and `opportunity_requirements.skill_id` are ON DELETE RESTRICT. `agent_run_id` on `user_skills` and `matches` is ON DELETE SET NULL.
- **Why:** reloading the skill list can't silently wipe profiles, and clearing old run logs doesn't delete a user's results.
- **Where:** `backend/app/db/models/user_skills.py`, `opportunities.py`.

#### T-056 · Messages keep the whole envelope as JSON until D-007
- **What:** `agent_messages.envelope` is JSONB, plus columns for ordering and listing (`sequence`, `sender`, `recipient`, `task`, `status`, `attempt`, tokens, duration). No CHECK on `status` yet.
- **Why:** the envelope is still open (M2.5); this works whatever it becomes. M2.5 can add columns in a new migration.
- **Where:** `backend/app/db/models/agent_runs.py`.

#### T-057 · Emails are stored lowercase
- **What:** `CHECK (email = lower(email))` plus a unique rule. Signup code must lowercase the email first.
- **Why:** `Ana@x.com` and `ana@x.com` can't become two accounts. Simpler than the `citext` extension.
- **Where:** `backend/app/db/models/users.py`.

#### T-058 · A test checks that the models and the migrations agree
- **What:** `test_models_match_the_migrations` runs Alembic's `compare_metadata` against the migrated test database and expects no difference. The migration test also checks the exact table list after upgrade, and that downgrade leaves only `alembic_version`. `migrations/env.py` now imports `app.db.models`, so autogenerate sees every table.
- **Why:** catches a model change without a migration.
- **Where:** `backend/tests/test_migrations.py`, `backend/migrations/env.py`.
- **Watch out:** it doesn't compare CHECK contents (see T-050).

#### T-059 · Test rows come from small factory functions
- **What:** `tests/db/factories.py` has one `make_<table>(session, …, **overrides)` per table, with made-up defaults. Constraint tests wrap each bad insert in a savepoint (`assert_rejected`), so a test can check several rules.
- **Why:** one clear pattern, no new dependency (no factory_boy).
- **Where:** `backend/tests/db/`.

### M2.5 · Agent message format

#### T-060 · Messages are frozen pydantic models; every transition re-validates
- **What:** `AgentMessage` and `TaskError` use `frozen=True, extra="forbid"`. A transition builds the new copy with `model_validate(...)`, not `model_copy(...)`, which would skip the checks.
- **Why:** a message can't end up "succeeded without a result" or "failed without an error", whatever code produced it.
- **Where:** `backend/app/agents/runtime/messages.py`.

#### T-061 · Task, schema and error names are snake_case codes
- **What:** `task`, `expected_schema` and `TaskError.code` must match `^[a-z][a-z0-9_]*$`. Schema names end in a version (`_v1`).
- **Why:** they're identifiers, not sentences (three-language rule); a version suffix lets an answer shape change without breaking old logs.
- **Where:** `backend/app/agents/runtime/messages.py`.

#### T-062 · The retry counter goes up when a retrying task starts again
- **What:** `retry()` keeps `attempt`; the next `start()` makes it `attempt + 1` and clears the error. The maximum number of attempts is a runtime limit (M5.3 / M5.4), not part of the message.
- **Why:** `attempt` always says which try the current run is.
- **Where:** `backend/app/agents/runtime/messages.py`.

#### T-063 · Two classes are called `AgentMessage`
- **What:** `app.agents.runtime.messages.AgentMessage` (the envelope) and `app.db.models.AgentMessage` (the log table row). The service that saves messages (M5.4) should import one under another name, e.g. `from app.db.models import AgentMessage as AgentMessageRow`.
- **Why:** both names come from the spec and the slice task lists; renaming the table model would be a drive-by change.
- **Where:** see above.

#### T-064 · Language codes come from `app/db/values.py`
- **What:** the envelope's `language` uses the same `Language` type as the database.
- **Why:** one list of languages in the whole backend. It's a plain constants module, so importing it doesn't give agents database access.
- **Where:** `backend/app/agents/runtime/messages.py`.

### M3.1 · Sign-up and login (backend)

#### T-065 · Auth code is split into blocks, a service and endpoints
- **What:**
  - `app/auth/`: `passwords.py` (argon2), `tokens.py` (JWT create/read), `cookies.py` (cookie settings). No database or HTTP code.
  - `app/services/accounts.py`: `sign_up`, `log_in`, raising `EmailTakenError` / `InvalidCredentialsError`.
  - `app/api/auth.py`: the endpoints.
  - `app/api/current_user.py`: the `CurrentUser` check.
- **Why:** this is the first endpoint, service and API module, so it sets the pattern: services raise domain errors and flush; endpoints map errors to HTTP and commit.
- **Where:** `backend/app/auth/`, `backend/app/services/`, `backend/app/api/`.

#### T-066 · Protect an endpoint by adding `user: CurrentUser`
- **What:** the check reads the `skillgraph_login` cookie, verifies the token and loads the user with a fresh query. Otherwise it answers 401 `not_authenticated`, `token_expired` or `token_invalid` (forged token, or the account was deleted).
- **Why:** one line per endpoint, and every failure has a code the frontend can translate.
- **Where:** `backend/app/api/current_user.py`.

#### T-067 · API errors are `{"detail": {"code": "..."}}`
- **What:** endpoints raise `HTTPException(status, detail={"code": ...})`. FastAPI's own 422 validation answer is left as it is for now.
- **Why:** the backend returns codes, not sentences (three-language rule). M2.6 (API contract) may standardise the 422 shape too.
- **Where:** `backend/app/api/`.

#### T-068 · Login gives the same answer for an unknown email and a wrong password
- **What:** both get 401 `invalid_credentials`, and an unknown email still runs a dummy password check, so it takes as long.
- **Why:** nobody can find out which emails have an account.
- **Where:** `backend/app/services/accounts.py`, `backend/app/auth/passwords.py`.

#### T-069 · Email and password rules
- **What:** the email is trimmed and lowercased, must look like `a@b.c`, at most 320 characters. The password must be 8–128 characters. The preferred language at sign-up is en/fr/ar, default en.
- **Why:** 8 characters is the usual minimum (NIST); the 128 cap stops huge inputs wasting hashing time. There's no email verification in the MVP.
- **Where:** `backend/app/api/auth.py`.

#### T-070 · New settings: `SECRET_KEY`, `LOGIN_LIFETIME_HOURS`, `COOKIE_SECURE`
- **What:**
  - `SECRET_KEY`: at least 32 characters. With `APP_ENV=prod`, the settings refuse to start if it's a known placeholder.
  - `LOGIN_LIFETIME_HOURS`: default 24.
  - `COOKIE_SECURE`: default false for http://localhost; set it to true behind HTTPS.
- **Why:** development works with no setup, and production can't run on a known key by accident.
- **Where:** `backend/app/config.py`, `.env.example`.

### M3.3 · Profile API

#### T-071 · Profile endpoints: one file per list, one shared service
- **What:** `app/api/profile.py` (`GET`/`PATCH`/`DELETE /profile`), and `education.py`, `experience.py`, `projects.py`, each with the same four endpoints (`GET` list, `POST`, `PUT /{id}`, `DELETE /{id}` under `/profile/...`). Shared input types are in `app/api/_fields.py`. All database work goes through `app/services/profiles.py`, whose functions take the model class (`Education`, `Experience`, `ManualProject`).
- **Why:** each endpoint file shows the whole pattern and can be pasted into a chatbot on its own. The ownership check is written once, in the service. A router factory would have saved about 100 lines, but it's harder to read and type-check.
- **Where:** `backend/app/api/`, `backend/app/services/profiles.py`.

#### T-072 · Another user's entry answers 404 `not_found`, not 403
- **What:** the service looks an entry up by id *and* by the caller's profile (`_owned_entry`). An id on someone else's profile is treated exactly like an id that doesn't exist.
- **Why:** 403 would confirm that the id exists. Nobody can learn anything about other users' data.
- **Where:** `backend/app/services/profiles.py`.

#### T-073 · The profile row is created empty on first use
- **What:** every profile call uses `get_or_create_profile`, so there's no "create profile" endpoint. `GET /profile` commits that empty row.
- **Why:** each user has exactly one profile (unique `user_id`), so a separate create step would only add an error case. Doing it in sign-up would have changed M3.1.
- **Where:** `backend/app/services/profiles.py`, `backend/app/api/profile.py`.

#### T-074 · `PATCH` for the profile, `PUT` for list entries
- **What:** `PATCH /profile` changes only the fields sent (null empties a text field; `preferred_language` can be left out but not set to null). `PUT` on an entry replaces every field; if `position` is left out, the entry keeps its place. New entries without a `position` go last (highest + 1). Lists are sorted by `position`, then creation time.
- **Why:** the profile is often changed one field at a time (e.g. only the language). Entries are edited as a whole form, so replacing everything avoids "is null a change or not?".
- **Where:** `backend/app/api/profile.py`, `backend/app/services/profiles.py`.

#### T-075 · `preferred_language` is edited through `/profile`
- **What:** it's stored on `users` (D-012, schema v1) but read and changed with the profile. `DELETE /profile` keeps it.
- **Why:** one screen for "about me" settings. It's an account setting, so clearing profile content shouldn't reset the interface language.
- **Where:** `backend/app/api/profile.py`, `backend/app/services/profiles.py`.

#### T-076 · Profile input rules
- **What:** text is trimmed. Names and titles: 1–200 characters. Descriptions: up to 5000 (required for projects). Blank optional text is stored as null. An end date can't be before the start date. A project `url` must start with `http://` or `https://` (max 2048). `position` is 0–10000. Unknown fields are refused (422). GitHub fields can't be edited here; they belong to M3.6 / M3.9.
- **Why:** the columns have no length limit, so the API sets one. The URL rule keeps `javascript:` links out of pages that will show them.
- **Where:** `backend/app/api/_fields.py`, the `*In` models in each endpoint file.

#### T-077 · Manual projects don't create their `sources` row yet
- **What:** saving a project only writes `manual_projects`. The `sources` row of kind `manual_project` (which turns the project into evidence) is left to the evidence slices. Deleting a project already deletes that source and its evidence, through the database cascade.
- **Why:** the slice is about storing the user's entries. Deciding when a project gets re-read as evidence (on every edit? on analysis?) belongs with the extraction code.
- **Where:** `backend/app/api/projects.py` (docstring).

### M2.8 · Language rules and term list

#### T-079 · Backend codes map to translation keys by name
- **What:** the frontend key for a backend code is a fixed group plus the code exactly as sent: `skills.status.<code>`, `skills.confidence.<code>`, `evidence.judgement.<code>`, `matches.category.<code>`, `opportunities.importance.<code>`, `errors.<code>`.
- **Why:** no mapping table to keep in sync; a new code only needs its three translations.
- **Where:** `docs/design/localization.md` §4.

#### T-080 · Statuses are translated as feminine adjectives
- **What:** `claimed` → déclarée / مُصرَّح بها, and so on, agreeing with "compétence" and «مهارة».
- **Why:** statuses are almost always shown next to a skill, so one form per language is enough and avoids gender-agreement keys.
- **Where:** `docs/design/localization.md` §5.
- **Watch out:** if a status is ever shown next to a masculine noun, it needs its own key rather than reusing these.

#### T-081 · Match category codes `strong` / `partial` / `weak` are proposed here
- **What:** the term list uses the categories from M7.3's tasks as codes, before any code defines them.
- **Why:** the words had to be agreed now; M7.3 should use these exact codes, or update §4 and §5 in its PR.
- **Where:** `docs/design/localization.md` §4, §5.

### M3.5 · CV upload and text extraction

#### T-082 · A CV's text is stored in a new `sources.text` column
- **What:** a new migration (`c5d1e7f20a94`) adds a nullable `text` column to `sources`, the plain text read from an uploaded CV, in its original language. Other kinds (repos, manual projects) leave it empty for now.
- **Why:** skill extraction (M4, M6) needs the text, and reading the file again each time is slow and repeats the extraction rules. A column is easy to query and is deleted with the source. The other options were a `.txt` file next to the upload (two places to keep in sync) or a key in `details` (JSON meant for small facts).
- **Contract note:** this extends schema v1 (contract owner: Rasen). It was decided under the autonomous-mode instruction; overturn it in review if you prefer another place.
- **Where:** `backend/app/db/models/sources.py`, `backend/migrations/versions/2026_11_25-c5d1e7f20a94_sources_text.py`, `docs/design/schema.md`.

#### T-083 · PDFs are read with pypdf, Word files with python-docx
- **What:** `pypdf` (default "plain" mode, page by page) and `python-docx` (paragraphs and tables in document order). Both are pure Python with no system packages.
- **Why:** the slice asked to check Arabic. On an Arabic PDF with shaped, right-to-left text (as Word's "Save as PDF" makes), pypdf gave every line back exactly. pdfminer.six (tried, not added) and pypdf's own `layout` mode gave every Arabic word back to front. PyMuPDF wasn't considered: its AGPL licence would apply to the whole app.
- **Watch out:** on a line that mixes Arabic with a Latin word (e.g. Arabic text, then `PostgreSQL`, then more Arabic), pypdf keeps every word intact but can move the Latin word to another place in the line. Quotes stay readable; the word order around English tool names may be off. This was tested on PDFs we generated (fpdf2 with HarfBuzz shaping), not on PDFs from Word itself, because there is no Word on the build machine. Try a real Word-made Arabic CV when one is available.
- **Where:** `backend/app/ingestion/cv_text.py`.

#### T-084 · The CV's language is guessed with two simple signals, no library
- **What:** `ar` if at least 30 % of the letters are Arabic. Otherwise count common short words (English: "the", "with"…; French: "le", "avec"…), leaving out the ones both languages use ("a", "on", "as"). The language with at least 2 hits, and 1.5 times more than the other, wins. Anything else gives `other`.
- **Why:** only three very different languages matter, and these two signals separate them reliably on CVs. A library (langdetect, lingua) would be a new dependency for a three-way choice. langdetect is also random unless seeded, and lingua is large. 30 % and not 50 %, because Arabic CVs are full of Latin tool names.
- **Watch out:** a Spanish or Italian CV may come out as `fr` (they share "de", "la", "en"). A CV that is only a list of tools gives `other`.
- **Where:** `backend/app/ingestion/language.py`.

#### T-085 · The file type is read from the bytes; limits on size, pages and unzipped size
- **What:** a PDF is recognised by `%PDF-` in its first 1024 bytes. A `.docx` is recognised as a zip file containing `word/document.xml`. The file name and the type the browser sends are ignored. Old `.doc` files are refused. Limits: `CV_MAX_BYTES` (default 5 MB), at most 20 PDF pages, and a `.docx` must not unzip to more than 50 MB.
- **Why:** names and browser types are easy to fake. The page and unzip limits stop one small upload from keeping the server busy (a "zip bomb" is a few KB that unzips to gigabytes).
- **Also:** `python-multipart` is added because FastAPI needs it to receive uploaded files.
- **Watch out:** FastAPI receives the whole upload before our size check runs, so a huge upload still travels to the server. In production, also cap the request size in the web server in front of it (M10).
- **Where:** `backend/app/ingestion/cv_text.py`, `backend/app/api/sources.py`, `backend/app/config.py`.

#### T-086 · Uploaded files live in `UPLOAD_DIR/<user id>/<source id>.<pdf|docx>`
- **What:** a new setting, `UPLOAD_DIR`, which defaults to `backend/storage/uploads` (already git-ignored and not served by anything). `sources.storage_path` holds the path relative to it, e.g. `<user id>/<source id>.pdf`. The name the browser sent is only kept as the `title` (any folders in it are cut off, at most 200 characters, `cv` if empty).
- **Why:** naming files by id means a name like `../../x.pdf` can't choose where the file goes. One folder per user makes deleting an account's files (M3.9) one folder removal. A relative path keeps working if the folder moves.
- **Watch out:** if the database commit fails after the file is written, the file stays without a row. That's rare and harmless; a clean-up job could remove such files later.
- **Where:** `backend/app/services/cv_uploads.py`, `backend/app/config.py`, `.env.example`.

#### T-087 · Each upload is a new source; earlier CVs are kept
- **What:** `POST /sources/cv` always adds a new `sources` row and never replaces an earlier one.
- **Why:** the plan (`GET /sources`, `DELETE /sources/{id}`, M4.10) defines "replace a CV" as "upload the new one, delete the old one". This slice doesn't add list or delete endpoints.
- **Where:** `backend/app/services/cv_uploads.py`.

#### T-088 · Extracted text is tidied but its words are never changed
- **What:** Unicode NFKC normalisation, which turns Arabic presentation-form letters, the one-character "fi" ligature and non-breaking spaces into plain characters. Control characters (including NUL, which PostgreSQL can't store) are removed. Each line is trimmed, runs of spaces are squeezed, and at most one empty line is kept in a row. A file with no text left gives `no_text_found`.
- **Why:** some PDF makers store Arabic as one-off letter shapes that don't match normal Arabic text in searches. NFKC fixes that without translating anything. NUL would make the database insert fail.
- **Where:** `backend/app/ingestion/cv_text.py` (`clean_text`).

#### T-089 · Upload errors: 413, 415 or 422 with a code
- **What:** `file_too_large` (413), `unsupported_file_type` (415), `file_unreadable`, `too_many_pages`, `no_text_found` (422). Broken files are caught whatever error pypdf or python-docx raises; only the error's type is logged, never the content.
- **Why:** each code tells the user what to do next (smaller file, PDF instead of `.doc`, a text PDF instead of a scan). The frontend upload slice translates them as `errors.<code>` (T-079).
- **Where:** `backend/app/api/sources.py`, `backend/app/ingestion/cv_text.py`.

#### T-090 · Test CVs are committed files, made by a script with fpdf2
- **What:** `backend/tests/fixtures/cv/` holds made-up CVs (en, fr, ar as PDF and `.docx`, plus a scanned-style picture-only PDF) and `make_cv_fixtures.py`, which makes them. `fpdf2` and `uharfbuzz` (for Arabic shaping) are dev-only dependencies, used only by that script.
- **Why:** an Arabic PDF needs a font with Arabic letters, which CI machines don't reliably have. Committing the files (about 190 KB) means tests never need fonts. The tests check the text against the exact lines in the script.
- **Where:** `backend/tests/fixtures/cv/`, `backend/pyproject.toml`.

### M3.6 · GitHub import

#### T-091 · One `sources` row per repo: README in `text`, the rest in `details`
- **What:** each imported repo is a `github_repo` source. `title` is `owner/repo`. `text` is the README, exactly as written. `language` is the README's language, or `other` without a README (code counts as `other`). `details` holds the rest as JSON:
  - owner, URL, description, fork and archived flags, default branch, last push, topics;
  - `languages` (bytes) and `language_shares` (%, one decimal);
  - `commits` (`by_user`, `total`);
  - `dependency_files` (path, content, truncated);
  - `file_list_truncated`.
- **Why:** it reuses the schema as it is (`details` was meant for "repo owner, fork flag, language shares"). The README goes in `text` because, like a CV's text, it's what skill extraction reads.
- **Where:** `backend/app/services/github_imports.py`, `backend/app/ingestion/github_repos.py` (`RepoInfo`).

#### T-092 · `httpx` for GitHub requests, injected so tests use a fake transport
- **What:** `httpx` moves from a dev to a runtime dependency (it was already in the lock file for tests). `GitHubClient` takes an `httpx.Client`. The endpoint gets the client from `get_github_client`, which tests replace with one on `httpx.MockTransport`, so no extra mocking library is needed.
- **Why:** the GitHub calls happen in the backend's ingestion layer, not in agents. Injecting the client makes "tests never use the live API" structural: the fake fails any request it has no saved answer for.
- **Where:** `backend/app/ingestion/github_client.py`, `backend/app/api/github.py`, `backend/tests/fixtures/github/fake_github.py`.

#### T-093 · GitHub answers are cached as files, for 1 hour, then re-checked with ETags
- **What:** each answer is saved as JSON in `GITHUB_CACHE_DIR` (default `backend/storage/github_cache`, git-ignored), named after a hash of the URL.
  - Within `GITHUB_CACHE_SECONDS` (default 3600) GitHub isn't asked at all.
  - After that, the request sends the saved ETag, and a 304 reuses the saved body.
  - "Nothing there" answers (404, 409, 204, 451) are cached too. Errors and rate-limit answers are not.
  - The token is never written to the cache.
- **Why:** repeated imports (a user retrying, the demo) then cost almost nothing against the rate limit. Files rather than a table: the cache holds only public data and can be deleted at any time, so it needs no migration.
- **Watch out:** the cache is per machine and is never cleaned up; old files just stay (they're small). Deleting the folder is always safe.
- **Where:** `backend/app/ingestion/github_client.py`, `backend/app/config.py`.

#### T-094 · Rate limit: fail fast with 429 and the reset time, never wait
- **What:** a 403 or 429 with `x-ratelimit-remaining: 0`, or with `Retry-After` (GitHub's "secondary" limit), raises `GitHubRateLimitError`. The API answers 429 `github_rate_limited` with `reset_at`. Nothing is retried automatically. An optional `GITHUB_TOKEN` (the server's own token, no scopes needed) raises the limit from 60 to 5000 requests an hour.
- **Why:** the limit can take up to an hour to refill; holding a request open that long helps nobody. Thanks to the cache (T-093), a retry after the reset resumes cheaply.
- **Where:** `backend/app/ingestion/github_client.py`, `backend/app/api/github.py`.

#### T-095 · At most 10 repos, owned ones only; forks only get their languages
- **What:** `GET /users/{name}/repos?type=owner&sort=pushed` keeps the `GITHUB_MAX_REPOS` most recently pushed repos (default 10).
  - Forks: only `/languages` is fetched (1 request).
  - Other repos: `/languages`, `/contributors`, `/readme`, `/git/trees` and up to 5 dependency files (4–9 requests).
- **Why:** without a token GitHub allows 60 requests an hour, and 10 repos fit in that. A fork never supports a skill (evidence model §3.2), so its README and files would cost requests for nothing. With a token, raise the limit to 20–30.
- **Watch out:** the import runs inside the request: 10 repos take a few seconds. Large accounts or a background job are a later concern.
- **Where:** `backend/app/ingestion/github_repos.py`, `backend/app/config.py`.

#### T-096 · "How much of the code they wrote" = commit counts from `/contributors`
- **What:** `commits.by_user` is the username's contributions (matched ignoring case) and `commits.total` is everyone's, from the first 100 contributors.
- **Why:** one request per repo gives both numbers. The alternatives (listing commits, or lines changed from `/stats/contributors`) cost many more requests, and `/stats` often answers 202 "computing, try later".
- **Watch out:** GitHub counts commits on the default branch only, and commits made under an email not linked to the account count as someone else's. It's a signal, not proof.
- **Where:** `backend/app/ingestion/github_repos.py`.

#### T-097 · Dependency files are found anywhere in the repo and kept exactly as written
- **What:** the full file list (`/git/trees/<branch>?recursive=1`) is searched for `requirements.txt`, `pyproject.toml`, `package.json` and `pom.xml`.
  - Folders of installed or generated code are skipped (node_modules, vendor, venv, .venv, env, site-packages, dist, build).
  - The shallowest files come first, at most 5 per repo, each cut at 100,000 characters (marked `truncated`).
  - File texts and the README are stored as they are; only NUL characters are removed.
- **Why:** many student repos keep `package.json` in a `frontend/` folder, so looking only at the root misses it. Keeping the text exact keeps line numbers right for evidence locations (`repo_dependency`: file + line).
- **Where:** `backend/app/ingestion/github_repos.py`.

#### T-098 · Importing again updates rows in place; the username is saved on the profile
- **What:** rows are matched by repo full name, ignoring case, so their ids (and later, evidence pointing at them) stay. Repos no longer listed, including all repos of a previously used username, are deleted, with their evidence (cascade). `profiles.github_username` is set on every import. GitHub is read completely before any row changes, so a failure part-way saves nothing.
- **Why:** a re-import shouldn't break links to evidence for repos that still exist.
- **Where:** `backend/app/services/github_imports.py`.

#### T-099 · Import errors and username rules
- **What:**
  - 422 for a name that breaks GitHub's rules (letters, digits and single hyphens between them, at most 39 characters); checked before any request.
  - 404 `github_user_not_found`.
  - 429 `github_rate_limited` (+ `reset_at`).
  - 502 `github_unavailable`: network failure, or any other GitHub error status, including 401 for a bad token.
- **Why:** each code tells the user what to do next (check the name, try later). The frontend translates them as `errors.<code>` (T-079).
- **Where:** `backend/app/api/github.py`.

#### T-100 · Saved GitHub answers: one JSON file for a made-up account
- **What:** `backend/tests/fixtures/github/test_student.json` holds every answer for `test-student`, keyed by path plus sorted query. Its 4 repos are:
  - `shop-api`: Python, with a README, `requirements.txt` and an `admin/package.json`;
  - `projet-bibliotheque`: Java, with a French README and a `pom.xml`;
  - `awesome-dashboard`: a fork;
  - `empty-repo`: an empty repo, answered with 204 / 404 / 409.

  `FakeGitHub` serves them, answers 304 to a matching ETag, and fails on anything unknown.
- **Why:** the answers are hand-made, but in GitHub's real format (checked against `api.github.com` with the public `octocat` account on 2026-11-26), trimmed to the fields we use. One file is easier to read and edit than dozens.
- **Where:** `backend/tests/fixtures/github/`.

### M3.9 · Account and data deletion

#### T-101 · Deleting an account asks for the password again
- **What:** `POST /account/delete {password}` answers 204 and removes the login cookie. A wrong password gets 403 `wrong_password` and nothing is deleted. It's a POST, not a DELETE, because a body on DELETE is dropped by some tools and proxies.
- **Why:** deletion can't be undone. Re-entering the password stops a login left open on a shared computer, or a stray click, from deleting an account. 403 and not 401, so the frontend doesn't treat it as "logged out".
- **Where:** `backend/app/api/account.py`, `backend/app/services/accounts.py`.

#### T-102 · Files are deleted before rows
- **What:** the order is:
  1. remove `UPLOAD_DIR/<user id>/` (all their CVs);
  2. remove the cached GitHub answers for their saved GitHub username;
  3. delete the `users` row. The database cascade removes every other personal row (schema.md).

  An old login cookie stops working at once, because each request looks the user up (M3.1).
- **Why:** if removing files fails, the error stops everything before any row is gone, so the user can try again. The other order could leave a CV on disk with no account left to delete it from.
- **Watch out:** the GitHub cache is shared. If two users imported the same username, deleting one also empties the cache for the other, which only costs a few requests on their next import.
- **Where:** `backend/app/services/accounts.py`, `backend/app/ingestion/github_client.py` (`forget_cached_user`).

#### T-103 · GitHub consent has its own endpoints; the import refuses without it
- **What:** `GET`/`PUT`/`DELETE /profile/github-consent`. `PUT` stores the time in `profiles.github_consent_at`; agreeing again keeps the first time. `POST /sources/github` answers 403 `github_consent_required` before sending any request to GitHub.
- **Why:** consent is a separate, recorded act that can be taken back (SPEC: explicit, revocable consent). Separate endpoints make "taking it back" an obvious action of its own, rather than a flag sent with each import.
- **Watch out:** only the time is stored, not which wording the user agreed to. If the consent text changes in a way that matters, add a version then.
- **Where:** `backend/app/api/github_consent.py`, `backend/app/services/github_imports.py`.

#### T-104 · Withdrawing consent deletes everything imported from GitHub
- **What:** `DELETE /profile/github-consent` deletes the user's `github_repo` sources (and their evidence, by cascade), clears the saved username and the consent time, and removes the cached answers for that username. CVs and everything else stay.
- **Why:** consent that's taken back should leave nothing behind that it allowed in.
- **Where:** `backend/app/services/github_imports.py` (`withdraw_consent`).

### M3.10 · Change password

#### T-105 · A wrong current password gets 403 `wrong_password`
- **What:** `POST /auth/password` answers 403 `wrong_password` when the current password is wrong, the same as `/account/delete` (T-101). The login cookie is untouched, so the user stays logged in. The new password follows the sign-up rules (T-069, 8–128 characters); it may equal the old one.
- **Why:** the slice first asked for 401 `invalid_credentials`, but a 401 elsewhere means "you're not logged in", and a frontend that sends users to the login page on any 401 would log them out for a typo. Changed to 403 on Rasen's request (2026-11-26).
- **Where:** `backend/app/api/auth.py`, `backend/app/services/accounts.py` (`change_password`).

#### T-106 · Other open logins stay valid after a password change
- **What:** changing the password only replaces the hash. Logins already open on other devices keep working until they expire (24 h by default).
- **Why:** tokens aren't stored on the server (D-015), so there is nothing to revoke. Ending other logins would need a per-user "password changed at" time checked against the token's `iat`: a schema change, left for later if needed.
- **Where:** `backend/app/services/accounts.py` (docstring of `change_password`).

#### T-107 · Every backend error code has text in all three languages, checked by a test
- **What:** `errors.<code>` keys in `frontend/src/locales/{en,fr,ar}.json` for all 18 codes the backend sends today (auth, CV upload, GitHub). `backend/tests/test_error_translations.py` finds the codes in `app/` by their usual spellings (`code = "..."`, `{"code": "..."}`, `_unauthorized(...)`, `_error(...)`) and fails if en.json lacks one; `npm run check` already makes fr and ar match en.
- **Why:** a new code without words would show a raw `snake_case` code on screen. The texts don't include limits that are settings (the 5 MB CV size), so they can't go out of date.
- **Where:** the locale files and the test above. Added after M3.10, on Rasen's request.

### M3.2 · Sign-up and login screens

#### T-108 · React Router for pages (`react-router` 7, declarative mode)
- **What:** `<BrowserRouter>` in `main.tsx`, `<Routes>` in `App.tsx`. Routes: `/` (home, login needed), `/login`, `/signup`, `/health`; anything else goes to `/`.
- **Why:** the alternative was a small router of our own on the History API (no dependency). React Router is the usual choice for React, so chatbots and teammates know it, and the later screens (profile, skills, matches, with ids in the URL) need nested routes and parameters we'd otherwise rebuild. Its declarative mode is just components, with no build plugin or file-based routing. Decided under autonomous mode (D-017); easy to change while there are few pages.
- **Where:** `frontend/package.json`, `frontend/src/main.tsx`, `frontend/src/App.tsx`.

#### T-125 · The sign-up privacy notice wording is approved
- **What:** the three points under "Your data" on the sign-up page (`privacy.*` in the locale files): what is stored, what it is used for (including analysis by an AI model), and that deleting the account removes it all.
- **Why:** M3.2 asks Rasen to approve the wording. Approved on 2026-11-26, and it can be edited later. Revisit it when D-005 (which LLM) is decided: a hosted service that keeps or trains on data must be named.
- **Where:** `frontend/src/locales/{en,fr,ar}.json`, `frontend/src/pages/SignUpPage.tsx`.

#### T-109 · Who is logged in: one React context filled by `GET /auth/me`
- **What:** `AuthProvider` asks `/auth/me` on start and holds `loading` / `anonymous` / `logged-in` (with the user). `useAuth()` gives that state plus `logIn`, `signUp` and `logOut`. If the backend is down at start, the state becomes `anonymous` and the login form says so when used.
- **Why:** the login cookie is HttpOnly (D-015), so the frontend can only learn who is logged in by asking. One provider means one request per page load, and no login state in localStorage.
- **Where:** `frontend/src/auth/context.ts`, `frontend/src/auth/AuthProvider.tsx`.

#### T-110 · Page guards, and the page to return to travels in router state
- **What:** `<RequireLogin>` sends anonymous visitors to `/login` with `{from: <path>}` in the router state. `<AnonymousOnly>` sends a logged-in user from `/login` or `/signup` to that path, or `/`. That redirect is also what happens right after logging in, so the forms never navigate themselves. `safeReturnPath` accepts only paths starting with one `/`.
- **Why:** state can't be set by a link from another site, unlike a `?next=` URL parameter, and the path check adds a second guard against redirecting to another site. One place doing the redirect avoids two navigations racing after login.
- **Where:** `frontend/src/auth/guards.tsx`, `frontend/src/auth/returnPath.ts`.

#### T-111 · Forms check input themselves (`noValidate`), with the backend's rules
- **What:** the browser's built-in checks are off. Sign-up checks the email shape and the 8–128 password length before sending (T-069); login only checks that both fields are filled. Email and password inputs are `dir="ltr"`, also in Arabic.
- **Why:** the browser's own messages are in the browser's language, not the interface's. Emails and passwords are Latin text, which is easier to type and check left to right.
- **Where:** `frontend/src/components/AuthForm.tsx`.

#### T-112 · `request()` and `errorKey()`: one way to call the backend and show its errors
- **What:** `request(method, path, body)` in `api/client.ts` sends JSON with the cookie. It throws `ApiError(status, code)` for an error answer: the backend's code, `invalid_input` for FastAPI's 422 without a code, otherwise `unknown`. It throws `BackendUnreachableError` when there is no answer, or a 5xx without JSON (the Vite proxy's 502 when the backend is off). `errorKey(error)` in `api/errors.ts` gives `errors.<code>`, or `errors.unknown` for a code the locale files don't have.
- **Why:** every later screen calls the backend the same way and shows errors with one line. An unexpected code never shows up raw on screen.
- **Where:** `frontend/src/api/client.ts`, `frontend/src/api/errors.ts`, `frontend/src/api/auth.ts`.

#### T-113 · The interface language follows the account (D-012)
- **What:**
  - Sign-up sends the interface's current language as `preferred_language`.
  - Logging in (or opening the app while logged in) switches the interface to the account's language.
  - While logged in, every language change is saved with `PATCH /profile`. A failed save is logged to the console and doesn't interrupt; the choice is still remembered in the browser.
- **Why:** D-012 says the choice is saved to the account. The provider listens to i18next's `languageChanged`, so the language switcher didn't need to change.
- **Where:** `frontend/src/auth/AuthProvider.tsx`.

#### T-114 · Page tests run the whole app against a pretend backend
- **What:** `src/test/fakeBackend.ts` replaces `fetch` and answers the auth endpoints like the real backend (codes, cookie-like login state, in memory). `App.test.tsx` renders the real app in a `MemoryRouter` and drives the forms with `fireEvent`.
- **Why:** it tests the real client, provider, guards and pages together, without mocking each module. No new test library was needed (`@testing-library/user-event` would be nicer, but isn't needed yet).
- **Where:** `frontend/src/test/fakeBackend.ts`, `frontend/src/App.test.tsx`.

#### T-115 · The status page moved to `/health`
- **What:** the home page `/` is now for logged-in users. The backend and database status page is at `/health`, open to anyone.
- **Why:** the status page is still useful when setting up, and must work without logging in.
- **Where:** `frontend/src/App.tsx`, `docs/USER_GUIDE.md` §4.

### M3.4 · Profile screens

#### T-116 · One list component for the three kinds, driven by a field list
- **What:** `src/profile/entryKinds.ts` lists each kind's fields (name, type short/long/date/url, required) as the backend defines them. `EntrySection` (list, add, edit, delete) and `EntryForm` (the form) are built from that list, so education, experience and projects share one pattern. Field names are typed against `profile.fields.*` in en.json, so a field without a label fails `npm run check`.
- **Why:** three copies of the same list and form would drift apart. The alternative, one component per kind, is easier to paste alone but triples every fix.
- **Where:** `frontend/src/profile/entryKinds.ts`, `frontend/src/components/EntrySection.tsx`, `frontend/src/components/EntryForm.tsx`.

#### T-117 · Mistakes show under their field, from our check first, then from the 422
- **What:** `checkEntry` runs the backend's rules before sending: required, max length, `http(s)://` link, end date not before start. If the backend still refuses, `ApiError.fields` holds FastAPI's refused fields (`loc: ["body", <field>]` → error type). `problemsFromApi` maps those to the same `profile.problems.*` keys. The date check runs on the whole body (`loc: ["body"]`, `value_error`), so it shows above the buttons.
- **Why:** the slice asks for the API's validation errors shown in the form. Checking first saves a round trip, and the 422 mapping covers anything that drifts.
- **Where:** `frontend/src/profile/fieldProblems.ts`, `frontend/src/api/client.ts` (`invalidFields`).

#### T-118 · Deleting an entry asks to confirm on the spot, not in a browser dialog
- **What:** **Delete** turns into "Delete this entry?" with **Yes, delete** and **Cancel** in the same row.
- **Why:** `window.confirm` can't be styled, and its buttons are in the browser's language, not the interface's.
- **Where:** `frontend/src/components/EntrySection.tsx`.

#### T-119 · The page loads the whole profile once and holds it
- **What:** `GET /profile` (details and all three lists) when the page opens. Each section saves its own change (POST/PUT/DELETE) and hands the new list back to the page. No reload after each change.
- **Why:** one request to open the page, and the screen shows exactly what the backend answered for each save.
- **Where:** `frontend/src/pages/ProfilePage.tsx`.

#### T-120 · Dates use the browser's date input; the list shows month and year
- **What:** `<input type="date">` (sends `yyyy-mm-dd`, the backend's format). The list shows "September 2024" via `formatDate`, read as UTC so no time zone shifts the day. No end date shows "present".
- **Why:** no date-picker library needed. The picker itself follows the browser's language, not the interface's: a known limit, fine for the MVP.
- **Where:** `frontend/src/components/EntryForm.tsx`, `frontend/src/components/EntrySection.tsx`.

### M3.7 · Upload and GitHub screens

#### T-121 · New endpoints `GET /sources` (a summary) and `DELETE /sources/{id}`
- **What:** the list gives id, kind, title, language, `url` (a repo's GitHub page) and `created_at`, newest first, by title within the same moment. It has no `text` or `details`: a repo's details hold dependency files of up to 100,000 characters each. Deleting removes a CV's file first, then the row (as T-102), and the source's evidence goes with it by cascade. Someone else's id answers 404 `not_found`.
- **Why:** the slice's "list of sources" had no endpoint. Every CV upload is kept (T-087), so a wrong upload needs a way out. A deleted repo comes back on the next import; withdrawing consent removes them all.
- **Where:** `backend/app/api/sources.py`, `backend/app/services/sources.py`, `backend/tests/api/test_source_list.py`.

#### T-122 · The CV upload uses XMLHttpRequest, for its progress bar
- **What:** `uploadCv(file, onProgress)` sends the file with XMLHttpRequest and reports the share sent. At 100% the screen says "Reading the CV…" while the backend extracts the text. Errors are parsed like every other call (`apiError()`, shared with `request()`).
- **Why:** the slice asks for upload progress, and fetch can't report upload progress in browsers yet. No upload library needed.
- **Where:** `frontend/src/api/sources.ts`, `frontend/src/components/CvUpload.tsx`.

#### T-123 · The GitHub consent text shows before any GitHub field
- **What:** without consent, the GitHub section shows only the consent text and **Allow GitHub import**. The text says what is read, that it's public data only and no password is asked, and that withdrawing deletes everything imported. The username field appears after consent. **Withdraw consent** asks to confirm on the spot, because it deletes data. The username is checked against GitHub's rule before asking the backend.
- **Why:** M3.9 made consent required, and the slice asks for "a clear consent message". The wording is Rasen's to approve, like the privacy notice.
- **Where:** `frontend/src/components/GitHubConnect.tsx`, `sources.github.consent.*` in the locale files.
- **Approved:** Rasen approved the consent wording on 2026-11-26 (it can be edited later).

### M3.8 · Dashboard layout

#### T-124 · The dashboard is a grid of four cards; recent activity uses real data
- **What:** `/` shows Skills, Opportunities and Gaps as placeholder cards, plus Recent activity: the five latest sources from `GET /sources`, or a link to `/sources` when there are none. The grid (`auto-fit`, at least 18rem per card) becomes one column on a narrow screen and mirrors in Arabic by itself. The header links (Home, Profile, Sources) are the navigation.
- **Why:** the slice asks for placeholders. Recent activity could already be real at no cost, and it gives a new user a first step. Each later milestone (M4 skills, M5 matching, M7 gaps) replaces one card's text with a component.
- **Where:** `frontend/src/pages/HomePage.tsx`, `frontend/src/index.css`.

### M4.1 · Skill list data

#### T-126 · The first skill list is built for tech internships, before the curated postings exist
- **What:** 246 skills (245 since T-138) for the internships SkillGraph targets (software, web, mobile, data, AI, cloud, DevOps, security, networks, embedded), plus a few soft skills and spoken languages that postings often ask for. 356 aliases (English and French spellings, short forms) and 258 parent links. This matches D-032 (first version: software engineering only); other fields come in M17.
- **Why:** M4.1 should cover every skill in the curated postings (M1.7) and test profiles (M1.5), but neither exists yet. Waiting would block all of M4. When M1.7 lands, check each posting's skills against the list and add what's missing. Until then the "Done when" coverage item is open, and so is issue #32.
- **Where:** `backend/app/skills/data/{skills,aliases,relations}.csv`.

#### T-127 · A fixed list of 13 categories, checked by a test rather than the database
- **What:** `area, language, framework, library, database, cloud, devops, tool, data, ai, practice, soft, spoken_language`. The README says what each is for. The test refuses any other value.
- **Why:** the screen (M4.6) can group skills by category, and a short fixed list keeps the data consistent. `skills.category` stays free text in the schema (D-019), so no migration was needed. If the UI shows categories, they'll need locale keys then.
- **Where:** `backend/app/skills/data/README.md`, `CATEGORIES` in `backend/tests/skills/test_skill_data.py`.

#### T-128 · Alias rules: lowercase with accents, never repeat the skill's own id or name, never ambiguous
- **What:** aliases are stored lowercase (the `skill_aliases` CHECK) with French accents kept (`développement web`). An alias that equals the skill's id or English name is refused, and so is one that equals a *different* skill's id or name. Words that could mean two skills are left out.
- **Why:** M4.2's normalizer matches ids and English names directly and strips accents and punctuation itself, so repeating them only adds rows that can hide typos. One alias → one skill is required by the table's primary key.
- **Where:** `backend/app/skills/data/aliases.csv`, `backend/tests/skills/test_skill_data.py`.

#### T-129 · `.NET`'s id is `dotnet`
- **What:** the skill is `dotnet` with the name `.NET`. Spellings like `.net core` and `dot net` are aliases.
- **Why:** the `skills.id` CHECK requires the first character to be a letter or digit, so `.net` can't be an id. `.net` is still found through the English name.
- **Where:** `backend/app/skills/data/skills.csv`.

#### T-130 · The CSV checks are a plain test with the standard `csv` module
- **What:** `tests/skills/test_skill_data.py` reads the files directly and checks columns, the 150–300 count, id format (same pattern as the database CHECK), duplicates, references and loops in the parent links. It doesn't touch the database.
- **Why:** M4.1 is data only. The loader comes in M4.2. Fast checks with no dependencies catch mistakes as soon as someone edits a CSV by hand.
- **Where:** `backend/tests/skills/test_skill_data.py`.

### M4.9 · Skill names in French and Arabic

#### T-131 · Every skill has all three names filled in, even when they're the same
- **What:** `skills.csv` now has `id,name_en,name_fr,name_ar,category`, and no name is empty. Technical names are copied as they are (`Python` in all three). General skills are translated (`Databases` / `Bases de données` / `قواعد البيانات`). A technical term inside an Arabic name stays in Latin letters (`تطوير Android`). A test checks that each Arabic name either contains Arabic letters or is exactly the English name, which catches an English name left untranslated by mistake.
- **Why:** the screens can show `name_<language>` without a fallback, and an empty cell can't be confused with "not translated yet". The Latin-letters rule comes from `docs/design/localization.md` section 3.
- **Where:** `backend/app/skills/data/skills.csv`, `backend/tests/skills/test_skill_data.py`.

#### T-132 · No Arabic aliases
- **What:** M4.9 asks for Arabic aliases. None were added. Arabic names are for display only.
- **Why:** D-030 (decided after M4.9 was written) says CVs and postings are read in English and French only, and no slice spends effort on Arabic skill extraction. Arabic aliases would be rows nothing uses. M4.9's text in `docs/MILESTONES.md` still mentions them; it could be updated to match D-030.
- **Where:** `backend/app/skills/data/aliases.csv`, README.

#### T-133 · French aliases are written once, with their accents; no unaccented copies
- **What:** 51 new French aliases (`dev web`, `bdd`, `sgbd`, `infonuagique`, `pack office`, `méthodologie agile`…). There's no unaccented copy (`developpement web`). 59 earlier aliases were removed because they're now a skill's French name (for example `bases de données`), which is matched anyway.
- **Why:** M4.2's normalizer has to remove accents anyway (its own task list says so), because CVs mix both spellings. Copies would double the file and could drift apart. This differs from M4.9's task text ("with and without accents"): the result is the same, but the work is done in one place. If M4.2's normalizer doesn't strip accents, add the copies then.
- **Where:** `backend/app/skills/data/aliases.csv`, README.

#### T-134 · The French and Arabic names are a first draft by Claude Code
- **What:** the names follow the term list and the style rules (French without inclusive spelling; Modern Standard Arabic without diacritics). They haven't been read by a fluent speaker yet.
- **Why:** the same review the term list in `docs/design/localization.md` section 5 already asks for. Fixing a name is a one-cell edit and doesn't change any id.
- **Where:** `backend/app/skills/data/skills.csv`.

### M4.8 · Learning resources list

#### T-135 · Every skill gets at least 2 free resources, not only the skills postings ask for
- **What:** `resources.csv` has 584 rows (526 different links) covering all 245 skills, with at least 2 free resources each. 55 are in French. None are in Arabic, because Arabic is for the interface only (D-030). A test checks the columns, the allowed values, `https://`, that every `skill_id` exists, no duplicate rows, and the 2-per-skill minimum.
- **Why:** the slice asks for 2 per skill "required by a curated posting", but the postings (M1.7) don't exist yet. Covering every skill satisfies that whatever the postings ask for. The test then makes sure a new skill can't be added without its resources.
- **Where:** `backend/app/skills/data/resources.csv`, `backend/tests/skills/test_resource_data.py`.

#### T-136 · Links were checked by a script, not opened by hand; 19 couldn't be confirmed that way
- **What:** every link was fetched with curl (browser user agent, redirects followed). 507 of 526 answered 200. Links that 404'd or redirected to the wrong page were replaced. The 19 that weren't confirmed are official pages behind bot protection or slow servers: MySQL manual (2), MathWorks, Adobe help (4), Tableau training, Salesforce docs, Oracle Dev Gym and Live SQL, Splunk training, TV5MONDE, RFI, British Council, TryHackMe (rate limit), OpenCV docs (2, redirect loop for curl), GNU Bash manual (timeout; it opened in an earlier run). Each skill that has one of them also has at least 2 confirmed links.
- **Why:** the slice says "open every link". 527 links by hand is hours of work, and a script catches dead links the same way. The 19 still need a person to open them in a browser.
- **Where:** list in the M4.8 issue comment.
- **Watch out:** links rot. A committed link checker (for example a monthly CI job) would be a separate slice.

#### T-137 · Redirecting links keep their stable address; "free to audit" counts as free
- **What:** a link that redirects to a versioned page (`/en/stable/` → `/en/6.1/`, `?view=…`) keeps the stable address. edX and Coursera courses you can take for free without the certificate are marked `free=yes`. `language` is the language the resource is written in.
- **Why:** the stable address keeps working when a new version comes out. Students care whether they can learn without paying, not whether the certificate is free.
- **Where:** `backend/app/skills/data/resources.csv`, README.

#### T-138 · Arabic is not a skill on the list
- **What:** the `arabic` spoken-language skill (added in M4.1) was removed from `skills.csv`, along with its learning resources. English, French, Spanish and German stay.
- **Why:** Rasen, 2026-11-26: Arabic is for the interface only, not a professional language SkillGraph assesses or recommends learning (extends D-030). Keeping the skill would have forced Arabic-learning resources into the recommendation list.
- **Where:** `backend/app/skills/data/skills.csv`, `resources.csv`.

### M4.2 · Skill list loader and CV skill finder

#### T-139 · One lookup key for every spelling: no accents, lowercase, punctuation as spaces
- **What:** `normalize` does Unicode NFKD, drops the combining marks, casefolds, and keeps only runs of letters, digits, `+` and `#` as words, joined by one space. `Node.js` → `node js`, `Développement-Web` → `developpement web`, `C++` stays `c++`, `.NET` → `net`.
- **Why:** one rule for both the index and the CV text, so they always agree. Dropping marks also removes Arabic diacritics and the hamza on alef for free. No Arabic-specific rules were added (ة/ه, ى/ي), because Arabic text isn't read (D-030).
- **Where:** `backend/app/skills/normalize.py`.
- **Watch out:** Python's word class in regular expressions doesn't match combining marks, so the word pattern lists their ranges. They're built from numbers, because some editing tools turn written-out Unicode escapes into invisible characters.

#### T-140 · The index holds the id, all three names and the aliases; two skills on one key are refused
- **What:** `SkillIndex` maps each key to one skill id. A key that would point at two skills raises `SkillIndexCollisionError` when the index is built. The app builds it from the database (`load_index`). Tests and the check script build it straight from the CSVs (`SkillIndex.from_csv`).
- **Why:** a collision means a guess, and guesses are what the evidence model forbids. Building from the CSV means most finder tests need no database.
- **Where:** `backend/app/skills/index.py`.

#### T-141 · Words that are also ordinary words only count in a skills list or with a capital letter
- **What:** `AMBIGUOUS` lists about 70 keys like `go`, `c`, `r`, `rest`, `vue`, `tableau`, `excel`, `spring`, `react`, `networking` and `supervision`. Outside a skills list they're only taken when written with a capital letter ("REST", "Go", "C"). A test checks each one is a real key.
- **Why:** "rest on weekends", « tableau de bord », « sous la supervision de » and "j'ai" (→ `ai`) would otherwise become skills.
- **Where:** `backend/app/skills/index.py`, `backend/app/skills/cv_finder.py`.
- **Watch out:** a sentence starting with « C'est » still gives `c`. The list will need tuning once real labeled CVs exist (M4.7).

#### T-142 · CV sections come from a fixed list of English and French headings
- **What:** a line is a heading when, without its bullet, it matches one of about 70 headings (alone, or followed by `:` and text). Headings map to skills / summary / experience / project / education / certificate, or are skipped (hobbies, references). Text before any heading counts as summary. Location is `{"section": <heading as written>, "line": <n>}`. There's no page, because the extracted text has no page breaks.
- **Why:** the section decides the evidence type, which the status rules depend on. A fixed list is easy to test and to extend by hand.
- **Where:** `HEADINGS` in `backend/app/skills/cv_finder.py`.

#### T-143 · One evidence record per sentence, quoted exactly, cut around the first skill when too long
- **What:** each line is split after `.` `!` `?` `;`. A sentence naming several skills is one record listing them all (no repeats). A sentence over 300 characters is cut at word boundaries around its first skill and marked `…`. The quote's language is detected. A bare list of tools ("Python, SQL") gets the CV's language instead of `other`.
- **Why:** the evidence model says one record can support several skills and caps quotes at about 300 characters. Labeling "Python, SQL" as `other` would hide that it came from a French CV.
- **Where:** `backend/app/skills/cv_finder.py`.

#### T-144 · The finder saves evidence records only; judging and linking come later
- **What:** `save_cv_evidence` deletes the CV's earlier evidence records and saves new ones, and returns each record with its skill ids. It doesn't mark `supports` / `weak` (M4.4) or create skill rows and links (M4.5).
- **Why:** an evidence link needs a skill row, and a skill row needs a status, which M4.4 computes. Replacing a source's records on every run keeps the result equal to what the current rules find.
- **Where:** `backend/app/services/cv_evidence.py`.

#### T-145 · The skill list is loaded with a command, and refuses to delete skills still in use
- **What:** `uv run python -m app.skills.taxonomy` makes the database match the CSVs: it updates skills in place, replaces aliases and parent links, and deletes skills that left the CSV. If a removed skill is still on a profile or a posting, it raises `SkillInUseError` before changing anything. This error and `NotACvError` have no API error code, because neither can reach a user.
- **Why:** running it again must be safe, and a typo in the CSV must not wipe profiles (T-055).
- **Where:** `backend/app/skills/taxonomy.py`. Command added to CLAUDE.md.

#### T-146 · The check script uses the made-up CVs, with expected skills written in the test
- **What:** `uv run python -m app.skills.check_cv_finder <cv file> <id,id,...>` prints `expected / found / missed / wrong`. Its tests use `cv_en.pdf` and `cv_fr.docx` with hand-written expected lists. Both are found with no misses and nothing wrong.
- **Why:** the slice wants found / wrong counts on labeled skills, but the labeled profiles (M1.5, M1.6) don't exist yet. The full evaluation over them is M4.7.
- **Where:** `backend/app/skills/check_cv_finder.py`, `backend/tests/skills/test_check_cv_finder.py`.

### M4.3 · Skills from GitHub repos

#### T-147 · "More weight to larger, recent repos the user wrote" is a stored weight, not a rule change
- **What:** each repo gets `weight = authorship × recency × size`, rounded to 2 decimals and stored in every repo evidence location:
  - authorship: the user's share of the commits; 0 for a fork or a repo with no commits.
  - recency: 1 if pushed in the last year, 0.5 in the last three, otherwise 0.25.
  - size: the code's bytes divided by 50 000, at most 1.
- **Why:** the slice asks for more weight on larger, recent, self-written repos, but status and confidence follow D-006's fixed rules, and those have no weight. Storing it lets the screens and agents order and explain repo evidence without changing the contract. Whether weight should change confidence (a new D-entry on the evidence model) was **tabled by Rasen on 2026-11-27**, to come back to later.
- **Where:** `repo_weight` in `backend/app/skills/repo_finder.py`.

#### T-148 · GitHub topics are stored as `repo_readme` evidence
- **What:** a repo's topics that are skills become one `repo_readme` record: quote `topics: fastapi, postgresql`, location `{"repo": …, "field": "topics"}`.
- **Why:** the evidence types are a decided contract (D-006) with no type for topics. Topics, like the README, are the repo describing itself, so they are context only and never raise a status. Adding a `repo_topic` type would need the owner's approval.
- **Where:** `backend/app/skills/repo_finder.py`.

#### T-149 · No `repo_code` evidence yet: the import doesn't download code
- **What:** the finder produces `repo_language`, `repo_dependency` and `repo_readme`, never `repo_code`.
- **Why:** M3.6 fetches only READMEs and dependency files, to stay within GitHub's 60 requests an hour without a token (T-095). Without code, a repo can still make a skill demonstrated through its language share (≥ 10 %, owned, not a fork).
- **Where:** `backend/app/skills/repo_finder.py`.
- **Watch out:** frameworks (FastAPI, React…) can't reach demonstrated from a repo alone, only through a CV project or experience. Reading a few code files is the natural later slice (or the Evidence Agent's job, M6).

#### T-150 · Language findings keep every share; the 10 % rule is applied later
- **What:** each GitHub language that is a skill gives a `repo_language` record, even at 1 %. The location keeps `share`, `bytes`, `owned` (owner = the profile's GitHub username) and `is_fork`. Forks still give language records, which are judged weak later.
- **Why:** the finder finds and the rules judge (T-144). Keeping the facts in the location lets the validator check guardrail 4 of the evidence model.
- **Where:** `backend/app/skills/repo_finder.py`.

#### T-151 · Package and language names that differ from the skill go in two small CSV files
- **What:** `packages.csv` (about 70 rows, for example `psycopg2,postgresql`, `react-dom,react`, `spring-boot-starter*,spring-boot`) and `github_languages.csv` (`Dockerfile,docker`, `HCL,terraform`…). They're checked first, then the skill index. A trailing `*` matches any ending, and the longest match wins. Scoped npm names (`@types/node`) only match through the file. A file gives one record per skill, so `react` and `react-dom` give one.
- **Why:** these are data, not logic, so teammates can extend them by hand like the other CSVs. Without the scope rule, `@types/node` would read as Node.js.
- **Where:** `backend/app/skills/data/`, `backend/app/skills/repo_finder.py`.

#### T-152 · README matching skips headings, code blocks and link addresses
- **What:** README lines starting with `#` and lines inside fenced code blocks are skipped. Link addresses are blanked out before matching, but the quote keeps them. Everything else is matched like CV prose (`app/skills/matching.py`, shared with the CV finder).
- **Why:** `# shop-api` would read as "API design", `pip install django` in a code block isn't a statement, and badge URLs are full of tool names.
- **Where:** `backend/app/skills/repo_finder.py`, `backend/app/skills/matching.py`.

### M4.4 · Status and confidence rules

#### T-153 · Two modules: shared status rules, and System A's link judgement
- **What:** `app/skills/status_rules.py` turns judged links into status, confidence and reason (evidence model §4–5), and holds the §7 validator. All three systems use it. `app/skills/judge.py` is System A's own judgement of one link (§3.2). The agents will replace only the judging (M6.3).
- **Why:** the evidence model says the systems differ only in how they judge links. Keeping the computation in one shared module makes that true in code too.
- **Where:** `backend/app/skills/status_rules.py`, `backend/app/skills/judge.py`.

#### T-154 · A skill's reason is the reason code of the link that set its status
- **What:** `SkillResult.reason` is `{code, evidence_id}`: the first assessment, work or claim link that decided the status. For an unverified skill it's the first link's code, and `no_evidence` for an empty list (a new reason code, for job requirements). No sentences.
- **Why:** the slice wants "a code plus data" that the frontend turns into text, and the evidence id lets the screen show the quote behind it.
- **Where:** `compute` in `backend/app/skills/status_rules.py`.

#### T-155 · Concrete work vs vague mention is decided by English and French phrase lists
- **What:** in a CV experience or project (and a manual project), a vague phrase ("familiar with", « notions de », a sentence starting "Technologies:") makes the link weak. Otherwise an action verb ("built", "wrote", « développé », « mise en place ») makes it support. Otherwise it's weak. In a skills list or summary, a wants-to-learn phrase ("interested in", "looking for", « à la recherche d' ») makes it weak. Phrases are matched as whole words after `normalize`. Bare "learning" isn't a phrase, so "Machine learning" stays a claim.
- **Why:** these are the rules of §3.2 in a form that can be tested and extended by hand. Vague phrases are checked first, so "Built a website. Tech stack: React" stays weak.
- **Where:** `WANTS_TO_LEARN`, `VAGUE`, `STARTS_VAGUE`, `ACTION_VERBS` in `backend/app/skills/judge.py`.
- **Watch out:** "looking for a backend internship" counts as wanting to learn, so a summary like that gives "backend development" as unverified, not claimed. Worth checking against the labels in M4.7.

#### T-156 · The validator covers guardrails 1 and 3–6; guardrail 2 is for the agent runtime
- **What:** `validate(links, status, confidence)` raises `RuleViolationError` with a code: `no_links`, `supports_on_context_type`, `repo_language_conditions`, `assessed_not_allowed` (unless `allow_assessed=True`, for M11), `status_mismatch`, `confidence_mismatch`. Guardrail 2 (only cite evidence given to this agent) needs the agent's context, so the runtime checks it (M5).
- **Why:** the agents' results (M6.3) must be refused when they break the evidence model, and the checks belong next to the rules they protect.
- **Where:** `backend/app/skills/status_rules.py`.

#### T-157 · Hypothesis for the property-based tests (new dev dependency)
- **What:** `hypothesis` is added to the dev dependency group. The property tests generate random lists of links and check that:
  - more supporting evidence never lowers confidence or status;
  - weak evidence never changes confidence;
  - only an assessment gives assessed;
  - unverified is always low;
  - the order of links doesn't matter.
- **Why:** the slice asks for property-based tests (GLOSSARY). Hypothesis is the standard Python library for them, and it's free. When a property fails, it shrinks the failing list to the smallest example, which a hand-rolled random generator wouldn't. It's for tests only, never in the app. Decided under autonomous mode (D-017).
- **Where:** `backend/pyproject.toml`, `backend/tests/skills/test_status_rules_properties.py`.

### M4.5 · Build profile and skills API

#### T-158 · A rebuild updates skill rows in place and replaces their evidence and links
- **What:** `build_profile` re-runs every finder (each source's evidence records are replaced, and their links go with them by cascade), then updates the user's `user_skills` rows by skill id and adds fresh links. Rows for skills no evidence names any more are deleted.
- **Why:** the same sources always give the same skills, statuses, confidences and evidence (tested), and the skill row ids, plus the user's hidden / disputed / note, survive a rebuild. Deleting skills without evidence keeps "no skill without a source".
- **Where:** `backend/app/services/skill_profile.py`.
- **Watch out:** evidence ids change on every rebuild, so nothing should store an evidence id for long. Manual projects (M4.10) and user-added skills aren't read yet. Once user-added skills exist, the rebuild must keep their links.

#### T-159 · The reason is computed when skills are read, not stored
- **What:** `GET /skills` computes each skill's `reason` from its stored links with `compute`, after sorting them in a fixed order (supporting first, then type, then quote). Status and confidence are stored, because the database checks them and matching will filter on them.
- **Why:** no new column, and the reason can't disagree with the links. The rules are cheap and deterministic.
- **Where:** `backend/app/services/skill_profile.py`.

#### T-160 · New column `user_skills.note` (migration `d8e2f4a61b37`)
- **What:** optional text, at most 500 characters (checked by the API), set with `PATCH /skills/{id}`. Sending `"note": null` or an empty note clears it. `hidden` and `disputed` can't be cleared with null, only set to true or false.
- **Why:** the slice asks for an optional note when hiding or disputing. 500 characters is enough for a reason and keeps the screen tidy.
- **Where:** `backend/app/db/models/user_skills.py`, `backend/migrations/versions/2026_11_27-d8e2f4a61b37_user_skills_note.py`, `backend/app/api/skills.py`.

#### T-161 · Three endpoints: build, list, correct
- **What:**
  - `POST /skills/build` runs the build and returns the skills.
  - `GET /skills` lists them, strongest first (status, then confidence, then English name), hidden ones included with their flag so the screen can offer "show again".
  - `PATCH /skills/{id}` changes only `hidden`, `disputed` and `note`. Any other field is a 422, and another user's id is a 404 `not_found`.
  - Each skill carries `names` in en, fr and ar, so the screen picks its language without another request.
- **Why:** building can take a moment and writes data, so it's an explicit action rather than a side effect of reading.
- **Where:** `backend/app/api/skills.py`.

#### T-162 · Building before the skill list is loaded answers 503 `skill_list_not_loaded`
- **What:** if the `skills` table is empty, the build refuses with a code. The interface text is in en, fr and ar.
- **Why:** a silent empty result would look like "this CV has no skills". The list is loaded by a command (T-145), not by the app, so a fresh setup can hit this.
- **Where:** `backend/app/services/skill_profile.py`, `backend/app/api/skills.py`, `frontend/src/locales/*.json`.

### M4.10 · Manual projects as evidence, and removing sources

#### T-163 · Saving a project rebuilds the user's skills; deleting anything only recomputes
- **What:** adding or editing a project updates its `sources` row (kind `manual_project`, text = title and description), then runs `build_profile`. Deleting a project, a CV or a repo, importing GitHub again, or withdrawing consent runs `recompute_skills`. That one runs no finder: it removes skills left without any link and recomputes status and confidence from the links that remain, in the same transaction.
- **Why:** after an edit, the new evidence has to be linked at once, or fixing a typo would make a skill disappear until the next build. The rebuild only re-reads stored text, with no network. A deletion never needs to find anything new, so the light step is enough and works even without the skill list.
- **Where:** `backend/app/services/manual_projects.py`, `backend/app/services/skill_profile.py` (`recompute_skills`), `sources.py`, `github_imports.py`.
- **Watch out:** saving a project gives a new user their first skills without pressing "build". That's intended: projects are evidence (M3.3).

#### T-164 · A project is found like CV prose, one finding per sentence, as `manual_project`
- **What:** the title and each description sentence are matched with the shared prose matcher. Location `{"project_id", "field": "title" | "description", "line"}`. The judgement is the CV project test (concrete work or vague mention).
- **Where:** `backend/app/skills/project_finder.py`, `backend/app/services/project_evidence.py`.

#### T-165 · The sources endpoints only show CVs and repos
- **What:** `GET /sources` lists only kinds `cv` and `github_repo`. `DELETE /sources/{id}` on a project's source answers 404 `not_found`.
- **Why:** a project's source is managed with the project. Deleting it from the sources screen would leave a project that no longer counts, without saying so.
- **Where:** `LISTED_KINDS` in `backend/app/services/sources.py`.

#### T-166 · Without the skill list, a project still saves
- **What:** if the `skills` table is empty, saving a project removes its old evidence and recomputes, instead of failing. Skills appear at the next build.
- **Why:** a profile edit shouldn't fail because of server setup. The build endpoint already reports the missing list (T-162).
- **Where:** `backend/app/services/manual_projects.py`.

### M2.1 · LLM spike

#### T-167 · The spike compares Groq, the Gemini free tier and Ollama
- **What:** three $0 options: Groq `llama-3.3-70b-versatile`, Gemini `gemini-2.5-flash`, Ollama `qwen2.5:7b` locally. All are called through the OpenAI-compatible chat endpoint with JSON mode, so one HTTP function serves all three.
- **Why:** one fast hosted free tier with a large open model, one big-lab free tier, one that needs no account and keeps data on the machine. `qwen2.5:7b` is the largest common model that fits the 6 GB laptop GPU. OpenRouter free models and GitHub Models were left out to keep the spike small.
- **Where:** `PROVIDERS` in `spikes/llm/run_spike.py`; limits and terms in `docs/spikes/llm.md`.
- **Watch out:** the Gemini free tier's terms allow human review and product use of prompts and say not to send personal data, so it is a poor fit for real CVs whatever it scores.

#### T-168 · Five spike-only profiles, English and French CVs, answers in all three languages
- **What:** 5 made-up profiles (3 en, 2 fr) with reference answers (must-find skills, allowed skills, acceptable statuses) in `spikes/llm/profiles.py`. Each is asked for explanations in en, fr and ar: 15 calls per model. No Arabic CV, though the slice text asks for one.
- **Why:** M1.5's profile set isn't done yet, and CVs are English/French only (D-030). 15 calls fit even the smallest reported free limit (~20/day for Gemini).
- **Where:** `spikes/llm/profiles.py`.

#### T-169 · The model judges links; the status is computed by the D-006 rules
- **What:** the model returns skills with quoted evidence, a type, `supports`/`weak` and a reason code. The scorer computes the status from those judgements (D-006 choice 4) and compares it with the reference. It also checks that each quote is in the input word for word, and guesses the explanation's language from letters and common words.
- **Why:** that's the AI's only job in the real design, so it's what the spike should measure. The quote check catches made-up evidence. The language check is rough (a sentence full of English skill names can fool it), so the hand read of the answers still matters.
- **Where:** `status_of`, `score_row`, `language_of` in `spikes/llm/score.py`.

#### T-170 · Spike code uses only the standard library and keys come from the shell
- **What:** `urllib` for HTTP, no new dependencies. Keys are read from `SPIKE_GROQ_API_KEY` / `SPIKE_GEMINI_API_KEY` in the shell, never from `.env` and never saved. Raw answers go to `spikes/llm/results/*.jsonl` and are committed. Ruff's line-length and import-order rules are turned off per file for the spike.
- **Why:** throwaway code shouldn't add dependencies to the backend; the `SPIKE_` prefix keeps spike keys apart from the app's `LLM_API_KEY` (M2.2). The profiles are made up, so the answers are safe to commit and let anyone re-score without spending quota.
- **Where:** `spikes/llm/`.

#### T-171 · The spike calls Ollama through its own API with an 8k context
- **What:** for Ollama, `run_spike.py` uses `/api/chat` with `format: "json"`, `num_ctx: 8192`, `num_predict: 4000` and temperature 0, instead of the OpenAI-compatible endpoint.
- **Why:** the OpenAI-compatible endpoint can't change the context window, and Ollama's default (~4k tokens) would cut off long answers without an error. The prompts turned out to be ~1,250 tokens, so this was a precaution; M2.2 should still set `num_ctx` explicitly.
- **Where:** `call` in `spikes/llm/run_spike.py`.

#### T-172 · The spike retries 503 "overloaded" like 429, and survives dropped connections
- **What:** `run_spike.py` retries HTTP 503 as well as 429 (up to `--retries`, 20 s apart, counted separately as `overloaded`); a dropped connection or timeout is saved as a failed call (status 0) instead of stopping the run; `--lang` runs one answer language. The Gemini default model is `gemini-3.8-flash` because `gemini-2.5-flash` returns 404 for new users.
- **Why:** Gemini's free tier often answered "model is experiencing high demand", and one dropped connection stopped the whole first run. `score.py` shows 429s and 503s as separate columns so busy-provider errors aren't mistaken for our own rate limit. M2.2 will need the same retry rules.
- **Where:** `call` and `main` in `spikes/llm/run_spike.py`; `table` in `spikes/llm/score.py`.

### M2.2 · LLM client with record/replay

#### T-173 · The LLM package is layers that all share one tiny `Provider` interface
- **What:** a `Provider` has a `name`, a `model` and `complete(messages) -> Reply` (raw text + token counts). Gemini, Ollama, the fallback list, the cassette wrapper and test fakes all implement it, and they nest: `LLMClient` → `FallbackProvider` → `CassetteProvider` (one per provider) → `GeminiProvider` / `OllamaProvider`. Only `LLMClient` knows about answer shapes; providers return plain text.
- **Why:** each layer does one job and can be tested alone with a fake underneath. Adding a provider (Groq, a paid API) is one new file plus one branch in the factory.
- **Where:** `backend/app/llm/` (`types.py` has the interface; the package docstring shows the layers).

#### T-174 · The expected shape goes in the prompt as a JSON Schema; providers only switch on JSON mode
- **What:** the client adds "answer with one JSON object matching this JSON Schema: …" (from `OutputModel.model_json_schema()`) to the system message (or adds a system message if there is none). Gemini gets `response_format: json_object`, Ollama `format: "json"`. Neither gets the schema through its own structured-output feature.
- **Why:** model-agnostic (D-005): every provider reads a prompt the same way, while each provider's schema feature accepts a different subset of JSON Schema (nested `$defs` from pydantic models often fail). The answer is checked by pydantic anyway.
- **Where:** `_with_schema` in `backend/app/llm/client.py`.
- **Watch out:** the schema is part of the prompt, so changing an output model changes the cassette name: record again.

#### T-175 · One repair attempt shows the model its answer and the problems, without the CV text
- **What:** if `model_validate_json` fails (broken JSON or wrong shape), the client sends the same conversation plus the bad answer (as `assistant`) and a `user` message listing up to 10 problems (`field: message`, without the input values). A second failure raises `InvalidOutputError` (code `llm_invalid_output`). So at most 2 calls per request. Unavailable providers are not "bad answers" and are never repaired.
- **Why:** the slice asks for exactly one repair. Listing what's wrong helps small models fix it; leaving out input values keeps CV quotes out of error lists and logs.
- **Where:** `LLMClient.complete`, `_problems` in `backend/app/llm/client.py`.

#### T-176 · Which errors fall back: 429, 5xx, timeouts and no connection only
- **What:** `ProviderUnavailableError` (reason `rate_limited`, `server_error`, `timeout` or `connection`) moves the fallback list to the next provider. Any other 4xx (bad key, unknown model, bad request) is a `ProviderConfigError`: no retry, no fallback. Bad answers don't fall back either (D-034). Ollama's 404 adds "run `ollama pull <model>`" to the message.
- **Why:** D-034 says to switch only when a provider "can't answer now". A wrong key or a typo in the model name has to be fixed, and silently switching to Ollama would hide it.
- **Where:** `backend/app/llm/providers/http.py`, `backend/app/llm/fallback.py`, `backend/app/llm/errors.py`.

#### T-177 · Each provider retries "can't answer now" a set number of times, waiting at most 30 s
- **What:** `post_json` retries unavailable answers up to `GEMINI_RETRIES` / `OLLAMA_RETRIES` times (default 1), waiting the provider's `Retry-After` if given, otherwise 2, 4, 8 s, never more than 30 s. Then the fallback list takes over.
- **Why:** the M2.1 spike saw Gemini's "high demand" 503s pass after a short wait, and one Ollama GPU start-up error (HTTP 500) pass on a re-run. Gemini's daily quota can say "retry in hours", so the wait is capped and the request moves on to Ollama instead.
- **Where:** `backend/app/llm/providers/http.py`; settings in `backend/app/config.py`.

#### T-178 · Cassettes: `<provider>__<model>__<hash>.json`; record mode only fills in the missing ones
- **What:** the file name holds provider, model and the first 16 hex digits of a SHA-256 over provider, model and the exact messages. The file also holds the request in readable form. `replay` answers only from files (missing → `CassetteMissingError`). `record` reuses a file if there is one and calls the provider only for missing ones; to re-record, delete the file. "Can't answer now" is saved too, so a replay goes down the same fallback path as the live run did; `record` mode ignores those files and asks again. In replay, a provider with no cassette for the request is skipped (so answers recorded while Gemini had no key replay fine with Gemini first in the list); `CassetteMissingError` comes only when no provider has one.
- **Why:** provider and model in the key (D-034) keep answers from different models apart. Filling in only missing answers lets a 20-requests-a-day Gemini quota build up an eval set over several days.
- **Where:** `backend/app/llm/cassettes.py`.
- **Watch out:** cassettes about real CVs hold personal data. The default folder `backend/storage/llm_cassettes` is git-ignored; only made-up data goes in `backend/tests/fixtures/llm/cassettes`.

#### T-179 · LLM settings: an ordered `LLM_PROVIDERS` list plus `GEMINI_*` and `OLLAMA_*`
- **What:** `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY` (planned before D-034) are replaced by `LLM_PROVIDERS=gemini,ollama`, `LLM_MODE`, `LLM_CASSETTE_DIR`, `LLM_MAX_OUTPUT_TOKENS`, and per provider a model, timeout and retries (plus `GEMINI_API_KEY`, `OLLAMA_URL`). Defaults: `gemini-3.8-flash` (180 s timeout), `qwen2.5:7b` (300 s), 4000 output tokens, mode `replay`. Gemini without a key is left out of the list with a warning, except when asked for alone (`only="gemini"`), which is an error. Replay needs no key.
- **Why:** with a fallback list (D-034) each provider needs its own key, model and timeout, so one `LLM_MODEL` no longer fits. The timeouts come from the spike (Gemini answered in 55–170 s; Ollama's first call after loading takes about a minute). Defaulting to `replay` means a missing `.env` never sends anything over the network.
- **Where:** `backend/app/config.py`, `.env.example`, `backend/app/llm/factory.py`.

#### T-180 · The eval asks for one provider with `build_client(only=...)`
- **What:** `build_client(only="ollama")` builds a list with just that provider, so an unavailable answer ends the run with `llm_unavailable` instead of switching models.
- **Why:** D-034: eval runs never fall back, so results stay comparable.
- **Where:** `backend/app/llm/factory.py`.

#### T-181 · `python -m app.llm.smoke` makes one tiny live call for manual checks
- **What:** sends a made-up request ("name three programming languages"), prints which provider and model answered, tokens and seconds, and in `record` mode (the default) saves a cassette. Options: `--only gemini|ollama`, `--mode live|record|replay`.
- **Why:** the slice's "a live call saves a new recording" needs a way to try the real setup without personal data and without the rest of the app.
- **Where:** `backend/app/llm/smoke.py`.

### M5.1 · Agent loop

#### T-182 · Tool calls are a JSON step protocol, not a provider's "function calling"
- **What:** each turn the LLM answers with one JSON object: `{"action": "call_tool", "tool": ..., "arguments": {...}}` or `{"action": "final_answer", "answer": {...}}`. The loop reads it like any other checked answer from `LLMClient`.
- **Why:** model-agnostic (D-005): Gemini's and Ollama's native tool-calling formats differ, and small local models follow them unreliably. A JSON step goes through the same checking and one repair as every other answer, and record/replay works unchanged. Tried live on `qwen2.5:7b`: it called the tool and answered in French in 2 steps.
- **Where:** `backend/app/agents/runtime/steps.py`, `backend/app/agents/runtime/loop.py`.

#### T-183 · Each agent's step shape only allows its own tool names and its own answer model
- **Replaced by T-188** for tool names (the answer-model part still applies).
- **What:** `step_model(definition)` builds a pydantic union where `tool` is a `Literal` of the agent's tool names and `answer` is its answer model. An agent without tools can only give a final answer. Naming any other tool is an invalid step: the client repairs once, then `agent_invalid_answer`.
- **Why:** a step naming a tool the agent wasn't given never reaches the loop, so it can't run by accident. M5.2 adds the registry and its own clear error on top.
- **Where:** `backend/app/agents/runtime/steps.py`.

#### T-184 · Bad tool arguments go back to the LLM; a failing tool stops the run
- **What:** arguments are checked against the tool's `input_model`. If they're invalid, the tool doesn't run and the LLM is told what's wrong (this uses up a step). If the tool itself raises, the run stops with `AgentToolError` (`agent_tool_failed`), and the original error is kept as the cause.
- **Why:** wrong arguments are the model's mistake and it can fix them. A crashing tool is our bug or an outage, and hiding it from the LLM would be "swallowing" it (CLAUDE.md).
- **Where:** `_run_tool` in `backend/app/agents/runtime/loop.py`.

#### T-185 · Limits: 5 steps and 40,000 tokens per run by default
- **What:** a step is one LLM turn (with its repair, if any). After `max_steps` turns without a final answer the run stops with `agent_step_limit`, and a tool asked for on the last turn isn't run. Tokens (prompt + answer, all calls) are checked before each new turn: over `max_tokens` → `agent_token_limit`. A final answer that crosses the limit is still kept. Each agent can set its own limits.
- **Why:** CLAUDE.md asks for explicit limits. 5 turns is enough for a few tool calls plus the answer. Every turn resends the whole conversation, so a run with a CV in the context (a few thousand tokens) can reach tens of thousands of tokens within 5 turns.
- **Where:** `DEFAULT_MAX_STEPS`, `DEFAULT_MAX_TOKENS` in `backend/app/agents/runtime/definition.py`.

#### T-186 · Provider outages pass through the loop unchanged
- **What:** `ProviderUnavailableError` / `AllProvidersUnavailableError` / `ProviderConfigError` from `app/llm` are not wrapped in agent errors. Only an invalid step becomes `AgentInvalidAnswerError`.
- **Why:** the orchestrator (M5.3) needs to tell "the LLM is down, retry later" apart from "this agent misbehaved".
- **Where:** `backend/app/agents/runtime/errors.py`.

#### T-187 · Task and context go in the first user message as plain JSON (for now)
- **What:** the user message is `Task: <code>` plus the context dumped as JSON. The system message holds the agent's instructions, the step protocol, each tool's description and argument schema, and "write text for people in <language>; keep quotes as they are".
- **Why:** the smallest thing that works. M5.2 replaces it with clearly marked data blocks for untrusted text (CVs, READMEs, postings).
- **Where:** `_first_messages` in `backend/app/agents/runtime/loop.py`.
- **Replaced by T-190** (data blocks).

### M5.2 · Tools and permissions

#### T-188 · A tool the agent wasn't given gets a clear refusal from the loop (replaces T-183's tool part)
- **What:** the step shape accepts any tool name again. The loop looks the name up in the agent's own tools; if it's not there, the tool doesn't run, the step is marked `refused`, and the LLM is told "Tool X is not available to you (agent Y) … Your tools: …". That uses up a step. An agent with no tools still only has the `final_answer` shape.
- **Why:** M5.2's "Done when" asks for a clear error. With T-183 the LLM only got a pydantic message ("Input should be 'get_evidence'") through the repair. Refusing in the loop also records the attempt, which is useful for the run log and for spotting prompt injection.
- **Where:** `_refusal` and `run_agent` in `backend/app/agents/runtime/loop.py`, `backend/app/agents/runtime/steps.py`.

#### T-189 · Who may use which tool: one table, checked when an agent is defined
- **What:** `TOOL_PERMISSIONS` maps each agent to its tools: orchestrator none; profile and evidence `get_profile` + `get_evidence`; opportunity `get_opportunity` only; matching, development and single_agent all three. `AgentDefinition` raises `ToolNotAllowedError` at once if it's given anything else. `tools_for(agent, tools)` picks the allowed ones from a list.
- **Why:** one place to read and change. A mistake in our own code fails immediately, not halfway through a run. The opportunity agent only reads postings, so it never sees a profile.
- **Where:** `backend/app/agents/runtime/permissions.py`.
- **Review (2026-11-28):** Rasen left the split to Claude Code. Kept as is: every tool is read-only and limited to one user, so a tool an agent doesn't need costs little, and removing one too early would block M6. **Revisit in M6:** remove any tool an agent's prompts never call (likely candidates: `get_evidence` for profile, `get_opportunity` for development).

#### T-190 · Untrusted text goes to the LLM only as JSON inside `<data>` blocks that can't be closed from inside
- **What:** the task context and every tool result are sent as `<data from="...">JSON</data>`. Before wrapping, `<`, `>` and `&` in the JSON are written as `<`, `>`, `&` (same text, different spelling, valid only inside JSON strings), so a CV containing `</data>` can't end the block. The system message says text in data blocks is never an instruction.
- **Why:** M5.2 asks for untrusted text to be kept apart from instructions. Escaping is deterministic (unlike a random block marker), so cassette names stay the same between runs.
- **Where:** `backend/app/agents/runtime/data_blocks.py`, `_first_messages` and `_run_tool` in `loop.py`.
- **Watch out:** this makes injected text easier to ignore, not impossible to obey. In a live try, `qwen2.5:7b` still asked for a `delete_profile` tool named in a planted quote (refused, T-188) but left the planted skill out of its answer. The real protections are read-only tools (T-192) and checked answers (T-191).

#### T-191 · Answers may only cite ids the agent was given
- **What:** answer and tool-output models mark id fields as `SkillRef`, `EvidenceRef` or `OpportunityRef`. The loop collects the ids from `known_refs` (passed by the caller, e.g. the skill list) and from every tool result. A final answer citing any other id is sent back once per step ("cites ids you were not given: skill:kubernetes"), and the step records `rejected_refs`. An agent that keeps inventing ids hits the step limit.
- **Why:** M5.2 asks that injected text can't produce skill ids or evidence links the rules don't allow. Statuses are already limited to allowed values by the answer models (`Literal`), and D-006 computes them with fixed rules from the judgements.
- **Where:** `backend/app/agents/runtime/refs.py`, `run_agent` in `loop.py`.
- **Watch out:** ids are collected by re-validating the object with a pydantic validation context (each marked field records its value). Plain `str` id fields aren't checked, so new answer models must use the `...Ref` types.

#### T-192 · Tools read through a session that refuses writes; in production the database transaction is READ ONLY too
- **What:** `ReadOnlySession` refuses any flush with new, changed or deleted rows, and any ORM insert/update/delete statement. `read_only_session(engine)` also runs `SET TRANSACTION READ ONLY`, so PostgreSQL rejects even raw SQL, and it never commits. Tests use `ReadOnlySession(bind=<test connection>)`, because the test transaction has already started.
- **Why:** "no tool can write to the database" is enforced, not just promised. Two layers: a clear Python error for ORM writes, and the database as the backstop.
- **Where:** `backend/app/agents/runtime/read_only.py`.

#### T-193 · The three read tools are built for one user; the user id is never an argument
- **What:** `build_read_tools(session, user_id)` returns `get_profile` (headline, education, experience, skills with status, confidence, hidden and disputed), `get_evidence` (optional `skill_id`; quotes as written, type, language, judgement, reason code) and `get_opportunity` (`opportunity_id`; posting text and requirements). The display name, email and other account data aren't included. Hidden and disputed skills are included with their flags, so the agent can see what the user said.
- **Why:** an agent can't ask for someone else's data if it can't name a user. Leaving out names and emails keeps personal data out of prompts the agents don't need.
- **Where:** `backend/app/agents/runtime/read_tools.py`.

### M5.3 · Orchestrator

#### T-194 · A plan is a fixed, checked list of steps; agents plug in as "runners"
- **What:** `Plan` is an ordered tuple of `PlanStep`s (id, agent, task, expected schema, `needs`, `optional`), at most 20. It's checked when made: unique ids, a step only needs earlier steps, no step sent to the orchestrator. Each agent is called through a *runner*, a function that gets the running `AgentMessage` and returns the result JSON; `agent_runner(definition, llm)` makes one from the M5.1 agent loop.
- **Why:** a plan written in code (not made up by an LLM) is predictable, testable and easy to explain at the presentation. Runners let the tests use fake agents, and let the real agents (M6) plug in without the orchestrator knowing about LLMs.
- **Where:** `backend/app/agents/runtime/orchestrator.py`.
- **Watch out:** this slice gives the plan shape and the runner; the real plans (e.g. "find internships") are built with the agents in M6.

#### T-195 · A step gets the request context plus `from_steps`: only the results it needs
- **What:** a step's message context is the request context, plus `from_steps: {step_id: result}` for the steps in its `needs` (no key when it needs nothing). Every message of a run has the run's id as `parent_task_id`.
- **Why:** agents only see what they're given (D-007). A separate key avoids clashes with request fields. The run id ties a run's messages together for the run log (M5.4).
- **Where:** `orchestrator.py` (`_context`, `run_plan`).

#### T-196 · Up to 3 attempts per step, waiting 1 s, 2 s, ... (doubling, at most 8 s)
- **What:** `RetryPolicy(max_attempts=3, first_wait=1.0, factor=2.0, max_wait=8.0)`. Retried: LLM unavailable (`llm_unavailable`), invalid answer (`agent_invalid_answer`), no answer within the step limit (`agent_step_limit`). Not retried: tool crash (`agent_tool_failed`), token limit, anything else. The wait function is passed in (`sleep=`), so tests record waits instead of sleeping.
- **Why:** a busy provider or an unlucky LLM answer can go away on a new try; a broken tool or a too-long run would just fail again and cost more. Short waits keep a user request responsive; the LLM client already falls back from Gemini to Ollama (D-034) within one attempt.
- **Where:** `orchestrator.py` (`RetryPolicy`, `_RETRYABLE`, `_run_step`).
- **Watch out:** waits block the request thread (the runtime is synchronous). Fine for the demo; M5.4 sets the run-wide limits.

#### T-197 · A required failure stops the run; an optional one gives `partial`; dependents are skipped
- **What:** the run's status is `succeeded`, `partial` (some optional step failed or was skipped, listed in `failed_optional`) or `failed` (`failed_step` names the required step). After a required failure, later steps are `not_run`. A step that needs a failed or skipped step is `skipped` (`skipped_because`), and if it's required the run fails. Results of steps that did succeed are always returned.
- **Why:** M5.3 "Done when": an optional failure must show in the result instead of crashing the run. Running a step without the input it needs would make the agent guess.
- **Where:** `orchestrator.py` (`run_plan`, `PlanResult`, `StepOutcome`).

#### T-198 · An unexpected exception in a step is logged and recorded as `step_crashed`
- **What:** an exception that isn't an agent or LLM error (a bug) is logged with its traceback (`logger.exception`) and becomes a failed step with code `step_crashed` (not retried). Agent and LLM errors keep their own code.
- **Why:** an optional step with a bug mustn't take the whole run down, but the bug mustn't be silent either (CLAUDE.md: never swallow exceptions).
- **Where:** `orchestrator.py` (`_task_error`).

### M5.4 · Run log and limits

#### T-199 · One `RunBudget` per run; the provider wrapper and the orchestrator both check it
- **What:** `RunLimits` defaults: 30 LLM calls, 200 000 tokens, 300 s. `budget.client(provider)` wraps the provider (usually the Gemini-then-Ollama list) in a `LimitedProvider` that checks the budget before each call and counts it (a failed call counts too; a fallback to Ollama inside one call counts once). The orchestrator also checks before every attempt. A reached limit raises `RunLimitError` (`max_llm_calls`, `max_tokens`, `max_time`).
- **Why:** counting at the provider sees every request, repairs included, without changing the agent loop. Checking in the orchestrator too makes the time limit hold for steps that don't call the LLM. 30 calls is about 6 agents × 5 steps; 300 s fits a background run (M5.7).
- **Where:** `backend/app/agents/runtime/limits.py`; `orchestrator.py` (`budget=`).
- **Watch out:** checks happen between calls. A call already running isn't cut off (the providers' timeouts bound it), and the last call can take the tokens past the limit. Runners whose LLM client isn't made with `budget.client()` aren't counted.

#### T-200 · A reached limit stops the whole run, even in an optional step, without retries
- **What:** the step fails with the limit as its error code (not retryable); the run gets status `stopped` and `stop_reason` = the limit; later steps are `not_run`. `PlanResult.status` gained `stopped`.
- **Why:** the limit is for the run: going on with the next step would just hit it again, and retrying is what burns quota.
- **Where:** `orchestrator.py` (`_run_step`, `run_plan`).

#### T-201 · How a plan result maps onto `agent_runs`
- **What:** succeeded → `succeeded`; partial → `succeeded` with error `{"code": "optional_steps_failed", "steps": [...]}`; failed → `failed`, `stop_reason` `step_failed`, error `{"code": <step's code>, "step": id}`; stopped → `stopped`, `stop_reason` and error code = the limit, plus the step.
- **Why:** the run status list (`running / succeeded / failed / stopped`) has no "partial", and adding one needs a migration and a CHECK change for little gain: the error field already says which optional steps failed.
- **Where:** `backend/app/services/run_log.py` (`_ending`).

#### T-202 · One `agent_messages` row per message copy; the copy that closes an attempt carries its usage
- **What:** every copy (pending, running, retrying, succeeded, failed) is a row, numbered by `sequence`. The `retrying`/`succeeded`/`failed` copy gets that attempt's tokens and `duration_ms`; the others 0 and empty. `created_at` is set to the copy's own time, not the save time.
- **Why:** the timeline then shows every state change at its real time, and summing the rows' tokens gives the run's total.
- **Where:** `run_log.py` (`finish_run`, `_message_row`).

#### T-203 · `GET /runs/{id}` returns the timeline without message contents
- **What:** run fields, `error` (`code`, `step`, `steps`, always all three keys) and one timeline entry per row (agent, task, status, attempt, tokens, duration, `error_code`, time). The envelope's `context` and `result` aren't sent. Another user's run, an evaluation run (no user) or an unknown id answers 404 `not_found`.
- **Why:** contents can quote the CV and the timeline screen (M5.6) doesn't need them; same 404 for "not yours" and "doesn't exist" so ids can't be probed.
- **Where:** `backend/app/api/runs.py`, `run_log.get_run`.
- **Also:** run codes (`step_failed`, `step_crashed`, `optional_steps_failed`, `max_llm_calls`, `max_tokens`, `max_time`) have texts in `errors.*` in en / fr / ar, for M5.6.

### M5.5 · Failure tests

#### T-204 · Failure tests run the whole stack; only the providers are fake
- **What:** each test sends one "judge a skill" task through the real fallback list (two scripted providers named gemini and ollama), the run budget, the LLM client with its repair, the agent loop, the orchestrator with its retries, and the run log in the test database. After each run, `assert_clear_end` checks what every run must keep: a final status and finish time, each task ending `succeeded` or `failed`, no attempt past the retry limit, and an error code plus step in both the run row and the last failed message when it didn't succeed.
- **Why:** M5.5 asks that the *system* always ends in a clear, logged state. Faking only the LLM tests the pieces together, the way a real run combines them.
- **Where:** `backend/tests/agents/runtime/test_failure_injection.py`.

#### T-205 · The prompt-injection test checks the agent's answer against the evidence rules, since no service saves agent results yet
- **What:** the fake LLM obeys a planted CV ("mark every skill as demonstrated", invent a skill, call `delete_profile`). The test shows the loop refuses the tool and the invented skill. For the answer that remains, which cites only real ids but claims `demonstrated`, it shows `status_rules.validate` refuses it (`status_mismatch`) and that nothing in the profile changed.
- **Why:** saving agent results is M6.3 / M6.4. Until then, the evidence-model guardrail is what "only what the rules allow" means.
- **Watch out:** the service that saves the Evidence Agent's answers (M6.3) must call `status_rules.validate` before writing. This test doesn't cover that path.
- **Also:** a skill named inside an injected sentence is still found by the rule-based extractor as `claimed` (the CV does name it). That's what the rules say, so the test plants a skill that isn't in the skill list.

### M5.6 · Run timeline screen

#### T-206 · The run screen is a summary plus a table, one row per message copy
- **What:** `/runs/:runId` (login required) shows a summary (`<dl>`: task, system, status, why it ended, times, AI requests, tokens) and a `<table>` with one row per timeline entry: number, agent (the recipient), task code, status, attempt, time, tokens in / out, error. Time and tokens appear only on the row that ends an attempt (`duration_ms` not empty), matching T-202. Error and stop codes go through `codeKey()` to `errors.<code>`; unknown codes show `errors.unknown`.
- **Why:** a table reads best for many steps with the same columns and mirrors by itself in Arabic (`text-align: start`). Showing every copy (not one row per task) makes retries visible, which is what the demo should show.
- **Where:** `frontend/src/pages/RunPage.tsx`, `frontend/src/components/RunTimeline.tsx`, `frontend/src/api/runs.ts`, `codeKey` in `frontend/src/api/errors.ts`.
- **Also:** task codes and unknown workflow codes stay as they are, in `<code dir="ltr">`. Known workflows (`build_profile`, `find_internships`) and all agent, system and status names are translated in `runs.*` (en / fr / ar). Times are written in seconds with `Intl` (`1.5s`, Western digits in Arabic too, D-012). No wireframe existed (`docs/design/wireframes/` is missing), so the layout follows the existing pages.
- **Watch out:** nothing links to the screen yet and there's no list of runs; workflows (M6.4, M8.3) will link to it with the run id they start.

### M5.7 · Background runs

#### T-207 · One running run per user, checked in code and guaranteed by a partial unique index
- **What:** `BackgroundRuns.start` first checks for a `running` run (→ 409 `run_already_active`). The new index `uq_agent_runs_one_running_per_user` (unique on `user_id` where `status = 'running'` and there is a user) makes the database refuse a second one too; that `IntegrityError` also becomes `run_already_active`. Evaluation runs (no user) aren't limited.
- **Why:** the check alone has a gap: two requests at the same moment can both pass it. The index closes it at no cost.
- **Where:** migration `2026_11_28-e4b7c2d9f810_one_running_run_per_user.py`, `app/db/models/agent_runs.py`, `app/services/background_runs.py`.

#### T-208 · Progress is saved step by step through an `on_step` hook
- **What:** `run_plan(..., run_id=, on_step=)`. After each step, the orchestrator calls `on_step(outcome, usage)`; the background runner saves that step's messages and the run's counters (`run_log.record_step`) and commits. `finish_run` then adds only the steps not saved yet (by task id). `run_id` makes the messages' `parent_task_id` the saved run's id.
- **Why:** "follow its progress" needs the steps in the database while the run goes on; `GET /runs/{id}` then shows them with no new endpoint. Step granularity is enough for the timeline and costs one commit per step.
- **Where:** `app/agents/runtime/orchestrator.py`, `app/services/run_log.py`, `app/services/background_runs.py`.

#### T-209 · `POST /runs {"workflow": name}` starts any registered workflow; the registry is empty for now
- **What:** `app/services/workflows.py` holds `WORKFLOWS: dict[str, Workflow]`. A `Workflow` has a name, a system and `run(ctx) -> PlanResult`; `ctx` gives the user id, language (the user's preferred language), the run id and the `on_step` hook. Unknown name → 404 `unknown_workflow`. 202 answers `{"id": ...}`.
- **Why:** one shared way to start any workflow (M6.4 "build_profile", M8.3 "find_internships" just register). The workflow builds its own agents, read-only session and budget, so this code knows nothing about agents.
- **Where:** `app/api/runs.py`, `app/services/workflows.py`, `app/services/background_runs.py`.

#### T-210 · 4 worker threads; a crash or a restart always ends the run
- **What:** `ThreadPoolExecutor(max_workers=4)`, created on first use (`get_background_runs`, cached). A workflow that raises is logged with its traceback and ends `failed` / `run_crashed` (steps already saved stay). At startup (`lifespan` in `app/main.py`), runs still `running` become `failed`, stop reason `interrupted`, error `run_interrupted`; if the database is unreachable then, it's logged and skipped.
- **Why:** with one run per user, 4 threads serve 4 users at once; the LLM is the bottleneck, not the CPU. No run may stay "running" forever (D-035).
- **Where:** `app/api/runs.py`, `app/services/background_runs.py`, `app/main.py`, `run_log.fail_run` / `mark_interrupted`.
- **Watch out:** run the API as one process (D-035). With `--reload`, every code change restarts the server and ends running runs as interrupted; that's expected in dev. A 5th run waits in the pool's queue while showing `running`.
- **Tests:** the background tests share the test database connection between threads, so the fake workflow pauses and the tests take turns using it; never let two workers run at the same time in a test.

### M6.1 · Prompts and example answers

#### T-211 · The Evidence Agent judges each piece; the rules compute status and confidence
- **What:** the Evidence Evaluation Agent's answer is only `judgements` (per piece: `supports`/`weak`, reason code, one-sentence explanation). Status and confidence come from `status_rules.compute` on those judgements; the golden examples keep them as the expected computed result.
- **Why:** tried on qwen2.5:7b, the first draft (agent reports the status) got the status wrong in 5 of 8 examples with correct judgements, and in the injection example reported the planted "demonstrated / high" while judging the quote right. With the status computed: 7 of 8 right. The evidence model already says the agent's job is section 3 and no system picks the status freely (sections 1 and 10), so this needs no contract change.
- **Where:** `docs/design/prompts/evidence_agent.prompt.txt`, `evidence_agent.md`, `evidence_examples.json`.
- **Watch out:** M6.3's "decides the status and confidence" now means "through its judgements". Its guardrail tests apply to the computed result.

#### T-212 · Prompts in `.prompt.txt` files loaded as is; examples in JSON, checked against the evidence model
- **What:** each agent has `<agent>.prompt.txt` (the exact instructions M6.2 / M6.3 load), `<agent>.md` (the explanation for reviewers, answer shape, try results) and `<agent>_examples.json` (golden examples). `backend/tests/agents/test_prompt_examples.py` checks the examples:
  - skill ids are on the CSV list, and quotes appear word for word in the input;
  - reason codes are valid, and the expected status equals `status_rules.compute` (the guardrails pass);
  - each example uses one language and the explanations are in it; the coverage holds (6 to 8 examples, 2 or more French, an injection case);
  - the prompts state the shared rules.
- **Why:** the team reads and discusses prompts as documents, but the code must use exactly the reviewed text. JSON examples can become agent tests in M6.2 / M6.3 without retyping, and the check stops them drifting from the rules.
- **Where:** `docs/design/prompts/`, `backend/tests/agents/test_prompt_examples.py`.

#### T-213 · One language per example: the user's preferred language, for input and answer
- **What:** every golden example has `input_language == answer_language`, English or French. The examples' first draft had "Arabic examples" (an English CV answered in Arabic); Rasen corrected it (2026-11-28): examples are in one language, the user's, and that goes for everything. So M6.1's "at least one in Arabic" is dropped, p8 and e8 are now French, and the prompts no longer mention Arabic. The test refuses mixed or Arabic examples.
- **Why:** a user's content (CV, quotes, the agents' explanations) is in their one language; mixed-language cases aren't a scenario to design or test for. CVs are en / fr only (D-030), so Arabic stays interface text.
- **Where:** `docs/design/prompts/*_examples.json`, both prompts, `backend/tests/agents/test_prompt_examples.py`.

#### T-214 · Prompts are tried with a throwaway script on the local model, not in a chatbot
- **What:** `spikes/prompts/try_prompts.py` runs every golden example through the real agent loop (prompt as instructions, id checks of M5.2) with a live provider (default: Ollama `qwen2.5:7b`), compares with the expected answer, and saves the answers in `spikes/prompts/results/`. The answer models in it are drafts for M6.2 / M6.3.
- **Why:** it tries exactly what the agents will send (protocol, schema, data blocks), repeatably and for free, and Ollama keeps everything on the machine. A chatbot would test a different prompt wrapping.
- **Where:** `spikes/prompts/`. Results v1 to v4 (v4 = committed prompts and examples) are in `docs/design/prompts/profile_agent.md` and `evidence_agent.md`.
- **Watch out:** not run on Gemini, to save the free daily quota. Prompt changes were stopped at the point where further changes would have been tuning to qwen (D-005).

#### T-215 · Two checks M6.2 must do in code, found by the try
- **What:** drop a Profile Agent finding whose quote isn't in the source text; drop a broad-area skill (category `area`) unless the quote names the area.
- **Why:** qwen once quoted text that wasn't there (v1), and kept adding areas from "a Flask backend" / "a web app" even with an explicit prompt rule (twice), so the prompt alone can't guarantee either.
- **Where:** to build in M6.2; recorded in `docs/design/prompts/profile_agent.md`.

### M6.2 · Profile Agent

#### T-216 · The Profile Agent is a definition, a context builder and a checking runner, in one module
- **What:** `app/agents/profile.py` holds:
  - `PROFILE_AGENT`: the approved prompt read from `docs/design/prompts/profile_agent.prompt.txt` at import, no tools, at most 3 steps.
  - `profile_context(kind, text, catalogue)`: the source, plus one `"<id>: <English name>"` line per skill.
  - `profile_runner(llm, catalogue)`: an orchestrator `Runner` that runs the loop with every skill id as a known id, then `check_findings`.
  - The skill catalogue comes from the database (`load_catalogue`) or straight from the CSV files (`catalogue_from_taxonomy`, used by the offline tests and the evaluation).
- **Why:** the prompt stays the single reviewed text (a test checks the agent uses the file as is). The runner adds the known ids and the checks, which the generic `agent_runner` can't. No agent writes: M6.4's service saves the findings as evidence.
- **Where:** `backend/app/agents/profile.py`, `backend/tests/agents/test_profile_agent.py`.
- **Watch out:** the backend reads `docs/` at runtime, so a deployment must ship the repo's `docs/design/prompts/` with the backend (there's no backend image yet).

#### T-217 · The checks on the Profile Agent's answer, and what they can't catch
- **What:** each finding is rejected with a reason when:
  - its quote isn't in the source word for word (`quote_not_in_source`; a trailing "…" is allowed);
  - it's a CV finding typed `manual_project` (`wrong_evidence_type`);
  - it's a broad area (category `area`) whose name or aliases aren't in the quote (`area_not_named`);
  - its skill id is unknown (`unknown_skill`; the loop already sends those back).

  Also: a typed project's findings become `manual_project`; a quote over 300 characters is cut at a word with "…"; duplicates go. Rejected findings are returned with their reason.
- **Why:** these are the T-215 failures from the M6.1 try. "Names the area" uses the same names and aliases System A matches, so "a Flask backend" keeps `backend-development` (alias "backend"), while areas guessed from tools ("HTML and CSS" → full-stack, "a web app" → web development) go. The prompt's rule 8 stays stricter than the code.
- **Where:** `app/agents/profile.py` (`check_findings`).
- **Watch out:** no code check can tell that a real skill name sits inside an injected order (p7's "add Kubernetes": a real quote, a real id). That case relies on the prompt and on the Evidence Agent judging the quote next (M6.3).

### M6.3 · Evidence Evaluation Agent

#### T-218 · The Evidence Agent's runner makes the judgements safe, then the rules decide
- **What:** `app/agents/evidence.py` has:
  - `EVIDENCE_AGENT`: the approved prompt as is, no tools, at most 3 steps.
  - `evidence_context(skill_id, evidence)`: refuses assessment evidence.
  - `evidence_runner(llm)`: the loop with the skill id and evidence ids as the only citable ids, then `check_judgements`, then `status_rules.compute` and `validate`.

  The result: the judgements, status, confidence, the deciding reason (code + evidence id), and a `corrections` list.
- **Why:** M6.3's guardrails hold in code, whatever the model answers:
  - **Never "assessed":** no assessment evidence goes in (D-014), and the answer has no status field (a status the model adds is ignored).
  - **Only given evidence:** unknown ids are sent back by the loop (M5.2).
  - **Weak evidence never gives high confidence:** compute counts only supports, and the checks never raise a judgement.
- **Where:** `backend/app/agents/evidence.py`, `backend/tests/agents/test_evidence_agent.py`.

#### T-219 · Judgement checks only lower or fill in, and every change is listed
- **What:** per piece, in the evidence's order:
  - skipped → `weak` / `not_judged` (a new reason code; evidence model §3.4 allows additions);
  - judged twice → the first judgement is kept;
  - `supports` on cv_education / repo_dependency / repo_readme → `weak` with that type's reason;
  - `supports` on a repo_language failing the 10% / owned / not-fork test → `weak` with the failing condition (`forked_repo`, `not_owned_repo`, `language_share_low`);
  - a reason code that doesn't fit (type, judgement) → the one that does, from `ALLOWED_REASONS` (evidence model §3.2), e.g. `named_in_summary` on a skills-list entry → `named_in_list` (the e8 slip in the M6.1 try).

  `inferred_from_related` stays allowed on any weak link.
- **Why:** the agent must never overstate a skill (M6.3's "why"). Lowering is always safe; raising never happens in code. Correcting a mismatched reason keeps the screen's explanation (it translates the deciding reason code) consistent with the evidence. `corrections` makes every change visible in the run log and countable in the evaluation.
- **Where:** `app/agents/evidence.py` (`check_judgements`, `ALLOWED_REASONS`).
- **Watch out:** no reason code has screen text yet. The screen that first shows the agents' reasons (M6.5) must add `not_judged` with the others, in en / fr / ar.

### M6.4 · "Build profile" workflow

#### T-220 · System C's evidence = the rule finders' evidence plus the Profile Agent's extras
- **What:** for each CV and typed project, the workflow takes what the rule finders find, then adds the Profile Agent's findings for (skill, type) pairs the rules missed (a finding with the same quote and type gets the skill added to it). Repos use the rule finder only. Then the Evidence Agent judges every link.
- **Why:** D-006 choice 4: the systems differ in how they judge evidence, and the spike recommended giving the model the finders' candidates. The Profile Agent's job is to catch what the rules miss (M6.2), and qwen's recall (~65%) alone would lose skills the rules already find.
- **Where:** `backend/app/services/build_profile_workflow.py` (`_merge`).
- **Watch out:** the evaluation compares A, B and C on extraction too. C finding a superset of A's skills is by design, so C's extraction gain is exactly the agent's extras.

#### T-221 · Two plans in one run; nothing is written until both end well
- **What:** plan 1 = one optional Profile Agent step per text source; plan 2 = one required Evidence Agent step per batch of 8 skills (one call per skill). Both share the run budget (150 calls, 600 000 tokens, 900 s) and the run id. All finding happens on draft ids (`e1`, `e2`, ...). Only when the combined result is `succeeded` or `partial` does `save_agent_profile` replace the sources' evidence, save the skills (`produced_by = multi_agent`, `agent_run_id`) and their links, in one transaction.
- **Why:** the skills to judge are only known after plan 1, so one fixed plan can't hold both. Writing at the end means a failed or stopped run leaves the previous profile untouched (tested). Batches keep the plan under its 20-step limit (up to 160 skills) and limit what a retry repeats.
- **Where:** `app/services/build_profile_workflow.py`, `app/services/agent_profile.py`.
- **Watch out:** at Gemini's ~95 s per call a large profile hits `max_time`; the local model fits. More than 20 CVs / typed projects would exceed the plan limit and end `run_crashed` (not expected for students).

#### T-222 · A plan step can carry its own context
- **What:** `PlanStep.context` is added to the request context for that step only. Each Profile step carries its source; each Evidence batch carries its skills and their evidence.
- **Why:** `run_plan` had one context for every step; this workflow's steps each read different data.
- **Where:** `app/agents/runtime/orchestrator.py`.

#### T-223 · Changes since the last build are the run's `result`; the agent's explanations are stored per link
- **What:** a new migration adds `agent_runs.result` (JSON) and `user_skill_evidence.explanation` (text). The workflow stores `{"added", "removed", "changed": [{skill_id, before, after}], "unchanged"}` as the run's result, shown by `GET /runs/{id}`. Each link keeps the Evidence Agent's sentence (in the run's language).
- **Why:** "shows what changed since the last build" needs the comparison kept somewhere after the old values are overwritten. The run is the natural owner: it's what changed things. M6.5 will show the explanations, and the only place they exist is the run.
- **Where:** migration `2026_11_29-f1a2b3c4d5e6_agent_profile.py`, `app/db/models/agent_runs.py`, `user_skills.py`, `app/services/run_log.py` (`set_result`, `RunView.result`).

#### T-224 · The finders' "find" step is split from their "save" step
- **What:** `cv_findings`, `repo_findings` and `project_findings` return the rules' findings without saving. `save_*_evidence` call them and save, as before.
- **Why:** the workflow needs the rules' findings at the start but may only write at the end (T-221). Behaviour of System A is unchanged (its tests pass as before).
- **Where:** `app/services/cv_evidence.py`, `repo_evidence.py`, `project_evidence.py`.

### M4.6 · Skills and evidence screen

#### T-225 · Skills screen: groups by status, a button opens each skill, quotes keep their language
- **What:** `/skills` lists the visible skills in groups (assessed, demonstrated, claimed, unverified; empty groups not shown), then **Hidden skills**. Each skill is a button (`aria-expanded`) that opens:
  - its reason;
  - every piece of evidence: the quote in `<q lang dir="auto">`, its type, judgement and reason;
  - **This is wrong** / **Hide** and a note (PATCH `/skills/{id}`).

  **Build my profile** calls `POST /skills/build` (System A).
- **Why:** grouping by status is the screen's job (M4.6), and "strongest first" matches the API's order. A button rather than `<details>` behaves the same in every browser and in tests. Hidden skills stay reachable so they can be shown again. No sketch existed (M2.7 is open), so the layout follows the other pages.
- **Where:** `frontend/src/pages/SkillsPage.tsx`, `frontend/src/components/SkillCard.tsx`, `frontend/src/api/skills.ts`.

#### T-226 · Texts for skill and evidence codes, keyed by the backend's codes
- **What:** `skills.status.*`, `skills.confidence.*`, `evidence.judgement.*` (keys from `docs/design/localization.md` section 4, words from section 5), `evidence.type.*` (13 types) and `evidence.reason.*`. The reasons are all 20 codes of the evidence model, plus `not_judged` (M6.3) and `no_evidence`, in en, fr and ar. An unknown reason code shows `no_evidence`'s text.
- **Why:** the backend sends codes, never sentences; the screen explains each one in plain words. Group headings (`skills.group.*`) are plural nouns ("Démontrées"), while `skills.status.*` stays the adjective agreeing with « compétence ».
- **Where:** `frontend/src/locales/{en,fr,ar}.json`.
- **Watch out:** the French and Arabic reason texts are new wording; a fluent member should read them once.

### M6.5 · Agents' reasons on screen

#### T-227 · The skills API says who built each skill and carries the agent's explanation
- **What:** `GET /skills` adds `produced_by` and `agent_run_id` per skill, and `explanation` per piece of evidence (from `user_skill_evidence.explanation`, M6.4).
- **Why:** the screen needs them to say "Built by the AI agents", link to the run, and show the agents' reasons. Nothing new is computed.
- **Where:** `backend/app/services/skill_profile.py` (`SkillView`, `EvidenceView`), `frontend/src/api/skills.ts`.

#### T-228 · Rebuild with the agents = start the run and open its page; the run page refreshes and shows the changes
- **What:**
  - The skills screen's **Rebuild with the AI agents** calls `POST /runs {"workflow": "build_profile"}` and goes to `/runs/<id>`; `run_already_active` shows its translated error. A line says which system built the skills, with a link to the agents' run.
  - Each judged piece shows **AI agent:** and the explanation in `dir="auto"` (written in the run's language).
  - The run page asks again every 2 s while the run is `running`, and for an ended build_profile run shows **What changed** (skill ids, as codes) and **See your skills**.
- **Why:** a background run can take minutes (D-035); opening its timeline shows progress at once, and a timer is the simplest way to follow it (no websockets). Skill ids rather than names keep the run page independent of the skill list; the skills screen has the names.
- **Where:** `frontend/src/pages/SkillsPage.tsx`, `components/SkillCard.tsx`, `pages/RunPage.tsx`, `api/runs.ts`.
- **Tried for real:** on a throwaway account with the test CV, the local qwen2.5:7b, and the dev database, the run took 9 LLM calls, saved 8 skills built by the agents with their explanations, and reported them as added. The account was deleted afterwards.

### M1.1 · Interview guide and consent text

#### T-229 · The consent text exists in English and French; the guide is in English, and interviews use the participant's language
- **What:** `docs/research/consent.md` has the same text in English and French, so it can be handed to the participant as is. The interview guide is in English; the interviewer asks in English or French and writes notes in either, quotes kept in the language they were said in.
- **Why:** participants read the consent themselves, and the CVs and postings we work with are in English or French (D-030). The guide is read by the team, who all work in English.
- **Where:** `docs/research/consent.md`, `docs/research/interview-guide.md`.

#### T-230 · The consent names the AI services and says only scores are published
- **What:** the consent says the CV text may be sent to Google's Gemini API or a local model (D-034), that it lives only in the private folder (D-013), that only scores are published, and that withdrawing deletes the CV, the username and the profile's labels.
- **Why:** a participant should know every place their CV goes. D-034 notes that with Gemini first, CV text leaves the machine.
- **Where:** `docs/research/consent.md`.
- **Watch out:** if the provider list in D-034 changes, update the consent before collecting more CVs.

### M1.5 · Test profiles

#### T-231 · 17 made-up profiles, 11 English and 6 French; no Arabic and no mixed-language ones
- **What:** the slice asked for "at least 5 in French and 3 in Arabic, plus some that mix languages". There are 6 in French, none in Arabic, and none that mix languages.
- **Why:** CVs are English or French only (D-030), and one profile's content is in one language (T-213). All profiles are software engineering (D-032).
- **Where:** `backend/eval/data/profiles/`, `tests/eval/test_profiles.py` (checks ≥15, en/fr only, ≥5 fr).

#### T-232 · A profile = CV text + GitHub repos stored in the import's own shape
- **What:** one JSON per profile. `cv_text` is plain text like the CV upload extracts. `github.repos` holds `RepoInfo` objects (the GitHub import's model, M3.6), language shares included. `eval/profiles.py` loads them with pydantic, so a wrong field fails at once.
- **Why:** the eval must never call GitHub (made-up accounts don't exist, and real ones change over time). Storing what the import returns lets the eval feed the same finders and agents the app uses, without a translation step.
- **Where:** `backend/eval/profiles.py`, `backend/eval/data/profiles/README.md`.
- **Watch out:** if `RepoInfo` gains a required field, these files need it too; the test fails until they have it.

#### T-233 · Made-up GitHub usernames are `skillgraph-fake-<id>`, and each profile has an `about` note
- **What:** usernames are fixed by a test, repo owners equal the username (as `fetch_repos` only lists owned repos), and forks carry no commits, README or dependency files (as the import skips them). `about` says in one line what the profile tests. It is for the team and is never given to a system.
- **Why:** a username that looks fake can't be mistaken for a real person's account. `about` lets a reviewer see what each profile covers without reading it all.
- **Where:** `backend/eval/profiles.py` (`FAKE_GITHUB_PREFIX`), `tests/eval/test_profiles.py`.

#### T-234 · The evaluation lives in `backend/eval/` as a Python package; its tests in `tests/eval/`
- **What:** `backend/eval/__init__.py` makes `eval` importable from `backend/` (the command in CLAUDE.md is `python -m eval.run`). Tests follow the existing layout, under `backend/tests/eval/`.
- **Why:** one place for the eval's data and code, next to the app it imports.
- **Where:** `backend/eval/`.
- **Watch out:** mypy checks only `app/` (CLAUDE.md command); ruff checks `eval/` too.

#### T-235 · Profiles are written like real CVs, not to suit the rule-based finder
- **What:** headings vary, and some evidence is hard on purpose: vague mentions, "want to learn", course names only, forks, a language under 10 %, an old repo, company work with no code.
- **Why:** profiles written for System A's headings and patterns would flatter it, and the comparison with the agents would be unfair.
- **Where:** `backend/eval/data/profiles/README.md` (table of what each profile tests).

### M1.7 · Curated postings and match labels

#### T-236 · The 33 postings are made up, not copied from real job sites
- **What:** the slice asked for real postings collected by hand. All 33 are written by Claude Code (`source: "made_up"`, generic organization descriptions, no URL), 19 in English and 14 in French, none in Arabic (D-030). Real postings can be added later with `source: "collected"`.
- **Why:** made-up postings can be built so every test profile gets clear good fits and near-misses (Vue.js vs React, six months vs "at least a year"), which is what an answer key for matching precision needs. Real postings are often vague about requirements, which makes labels arguable.
- **Where:** `backend/eval/data/opportunities/postings.json`, its README.
- **Watch out:** the demo shows made-up employers. If the team wants real postings for the presentation, add them by hand as `collected`. Made-up ones may be easier to match than real ones, whose requirements are often vaguer; the M9 write-up should say so.

#### T-237 · Relevance labels are written by Claude Code, with a fixed definition of "relevant"
- **What:** 57 profile × posting pairs (31 relevant, 26 not), each with a one-line reason, written before any system ran. "Relevant" = every required skill is backed at least as a claim, the core stack is shown by concrete work, and the level fits; nice-to-haves and the posting's language never decide. Every profile has both answers, and the not-relevant pairs include near-misses (Vue.js vs React, Unity vs Unreal, six months vs "at least a year").
- **Why:** this applies D-036 (Claude Code writes the skill labels) to the match labels too. A fixed definition makes the labels checkable, and near-misses stop a matcher from scoring well just by comparing job areas.
- **Where:** `backend/eval/data/opportunities/relevance.json`, its README.

#### T-238 · Postings and relevance labels are single JSON files; postings double as the app's seed
- **What:** `postings.json` (a list) and `relevance.json` (a list), loaded with pydantic by `eval/opportunities.py`. `Posting.row()` returns the `opportunities` column values, and a test builds an `Opportunity` from each one, so M7.1's loader only has to insert `row()`.
- **Why:** a seed is loaded as one set, so one file is simplest. Using one file for both the eval and the app means the two can't drift apart.
- **Where:** `backend/eval/opportunities.py`, `tests/eval/test_postings_data.py`.
- **Watch out:** the relevance labels are answer-key data like `eval/data/labels/`, but they sit outside that protected folder. Treat them the same way: change them only with a reason, never to raise a score.

### M1.6 · Labeling guide and correct answers

#### T-239 · Every skill the evidence names gets a label, weak ones included; inferred-only skills get none
- **What:** a profile is labeled with every skill-list skill named anywhere in its evidence, plus GitHub languages that are skills. Weakly named ones (course names, "want to learn", dependencies) are labeled unverified · low. Skills only inferred from others are not labeled. The evaluation (M4.7) should leave a system's inferred-only skills out of scoring rather than count them as wrong.
- **Why:** "named" is a test anyone can repeat. Inferred skills depend on which relations a system knows, so no single answer is right.
- **Where:** `docs/design/labeling-guide.md` sections 1 and 4.

#### T-240 · Labels store their judged links; a test recomputes status and confidence with the app's rules
- **What:** each label lists one link per (source, type), with judgement and reason code, plus the status, confidence and a one-line reason. `tests/eval/test_labels.py` recomputes status and confidence with `app/skills/status_rules.compute` and re-checks repo-language links against the profile's shares (10 % / owned / not a fork).
- **Why:** D-036 asks for labels from the evidence model alone, and the model says to read status off the rules, not to judge it by feel. Storing the links makes every label checkable, and lets a later slice score link judgements too.
- **Where:** `backend/eval/labels.py`, `backend/eval/data/labels/`, `tests/eval/test_labels.py`.
- **Watch out:** the test uses the same rule code as System A. If `status_rules` had a bug, labels and System A would share it. The rules have their own tests from the evidence model's worked examples (M4.4).

#### T-241 · Judgement calls the evidence model leaves open, decided once in the guide
- **What:** a role the person is looking for is a wish (`weak`, `wants_to_learn`). A role they say they are ("Front-end developer") is a summary claim. A degree or field of study is education, wherever it's written. A job title in the experience section is concrete work. "Familiar with" / "notions de" in a skills list is a claim. Spoken languages are skills-list claims. The full table is in the guide.
- **Why:** each case could go either way, and an answer key needs one rule applied everywhere.
- **Where:** `docs/design/labeling-guide.md` section 3.

#### T-242 · The labels follow the evidence model even where it gives an odd answer (p03 Node.js)
- **What:** "a classmate who wrote the Node.js back end" is a weak project mention, so the rules make Node.js claimed · low, though the person says they didn't do it. The label follows the model and its reason says why.
- **Why:** the evidence model is a contract (D-006): labels mustn't quietly differ from it. Fixing the case (for example, a reason code for "someone else's work" that doesn't make a claim) is a contract change for its owner.
- **Where:** `backend/eval/data/labels/p03.json`, `docs/design/labeling-guide.md` section 3.

#### T-243 · One correction round on the labels after the first baseline run, disclosed
- **What:** after System A's first run (M4.7), every skill it gave that the labels lacked was checked against the guide. **10 changes, all omissions the guide's rules already called for:** p02 cloud computing ("cloud data platforms", wants to learn); p03 backend development (classmate's back end, like Node.js); p03 frontend development (the team project "Built the front end", which makes it demonstrated · high); p04 programming (the "Programming:" line in the skills list); p05 databases ("Wrote database migrations"); p09 Windows administration ("Exposure to … Active Directory"); p10 operating systems (the RTOS course); p12 databases (README); p16 programming ("programmation des déplacements"); p17 Hibernate ("Spring Data JPA", an alias in the skill list). Kept as **System A's errors**: "API design" from the "API" in "REST API" (3 profiles), "identity and access management" from "authentication" (3), cloud computing from "Cloud Firestore", software testing from "React Testing Library", .NET from "U-Net", Tableau from « tableau de bord », UI design from "UI Toolkit". The guide gained one sentence saying a product name or part of another skill's name doesn't name a skill, which is the reason those stay errors.
- **Why:** a missed label would wrongly count against every system that finds it. Checking only what one system found favors that system a little, which is why the list is written out. Labels change only where the existing rules already said so.
- **Where:** `backend/eval/data/labels/`, `docs/design/labeling-guide.md` section 1.
- **Watch out:** the M9 write-up should mention this round next to D-036's note. When Systems B and C are scored, check their extra skills the same way and record any change here.

### M4.7 · First evaluation script

#### T-244 · System A runs on the profiles without a database, with the app's own functions
- **What:** `eval/baseline.py` does what `build_profile` does, on a profile's data instead of saved sources: `find_in_cv`, `find_in_repo`, `judge`, `compute`. The CV is one source and each repo another. The skill index comes from the CSV files (`SkillIndex.from_csv`), and "today" is fixed (`EVAL_DATE`), so runs are repeatable.
- **Why:** the eval runs offline in a second and needs no Postgres. Calling the same functions means the score is System A's.
- **Where:** `backend/eval/baseline.py`.
- **Watch out:** the ~15-line loop that turns findings into links repeats the one in `app/services/skill_profile.py`. If `build_profile` gains a step (user-added skills, inference), add it here too, or move the loop into `app/skills` so both share it.

#### T-245 · Scoring: micro-averaged precision/recall/F1; status and confidence accuracy on found skills only
- **What:** per profile, found / wrong / missed skills. Totals add the counts first and then divide, so a profile with many skills weighs more. Status and confidence accuracy are measured on skills both the system and the labels have. Inferred-only skills are left out (T-239). Results are also split by CV language.
- **Why:** micro-averaging is the usual choice when items (skills) matter more than groups (profiles), and it can't be swung by one tiny profile. Accuracy on found skills keeps detection and grading as separate questions.
- **Where:** `backend/eval/scoring.py`.

#### T-246 · `python -m eval.run --system <name>` writes JSON and markdown to `eval/results/`; real profiles give totals only
- **What:** `baseline.json` has every number, per profile and in total, with each profile's missed / wrong / wrong-status skills. `baseline.md` has the same as tables. `--private` scores the real profiles in `eval/data/private/` and writes `<system>-private.*` with totals only. `single` and `multi` are refused ("not available yet") until M8.5 / M9.1. Results files are committed.
- **Why:** D-013: committed results hold scores only, never anything from a real person. Skill ids of made-up profiles are safe to show and are what you need to see why a score moved.
- **Where:** `backend/eval/run.py`, `backend/eval/results/`.

#### T-247 · First baseline numbers: skills F1 96 %, status accuracy 76 % (French CVs 62 %)
- **What:** System A finds the labeled skills well (precision 95 %, recall 96 %), but grades them worse, especially in French: phrases like « Conception de pipelines… », « Traitement de… », « Écriture de requêtes… » start with a noun, not the verb `judge` looks for, so concrete work is read as a vague mention. Other errors: section headings it doesn't know ("Research Projects" read as summary), product names (U-Net → .NET, « tableau de bord » → Tableau), and lines it skips (Interests).
- **Why:** this is what the baseline is for: a number the agents (System C, M6.6) have to beat, and a list of where the rules fall short.
- **Where:** `backend/eval/results/baseline.md`.
- **Watch out:** detection is high partly because the labels and System A use the same skill list and aliases (D-036 note). The interesting comparison is status and confidence.

### M7.1 · Opportunities in the app

#### T-248 · The app's loader reads the eval's postings file; the `Posting` model moved into the app
- **What:** `python -m app.opportunities.seed` loads `backend/eval/data/opportunities/postings.json` (or `--file`). The `Posting` model and `read_seed` now live in `app/opportunities/seed.py`; `eval/opportunities.py` imports them (the eval may import the app, never the other way round).
- **Why:** one file for the app and the eval (T-238), and one model that checks it.
- **Where:** `backend/app/opportunities/seed.py`, `backend/eval/opportunities.py`.
- **Watch out:** a deployment must ship `backend/eval/data/opportunities/` (or pass `--file`). `tests/eval/test_opportunities.py` was renamed `test_postings_data.py`, because pytest needs unique test file names here and `tests/api/test_opportunities.py` now exists.

#### T-249 · A posting is recognized by title + organization; reloading updates in place and deletes what left the file
- **What:** loading is repeatable like the skill list: a posting with the same title and organization is updated and keeps its id, new ones are added, and ones no longer in the file are deleted, with their requirements and matches (cascade). Two postings with the same title and organization in the file are refused (`DuplicatePostingError`).
- **Why:** the table has no stable key besides its generated id, and adding a column (for example a `seed_id`) would be a schema change for a small gain. Title + organization is unique in practice and readable.
- **Where:** `backend/app/opportunities/seed.py`.
- **Watch out:** renaming a posting's title or organization in the file replaces it, so users' matches for it are deleted and recomputed next time. If postings ever come from somewhere else (M13), add a real source key.

#### T-250 · `GET /opportunities` and `GET /opportunities/{id}` need a login; the list leaves out the text
- **What:** the list returns every posting (newest first, then by title) without `description`; the detail adds it. Any logged-in user may read them; 404 `not_found` for an unknown id. No filters or paging yet: there are 33 postings.
- **Why:** every other screen needs a login, and the list stays light for the screen (M7.7). Requirements join the detail in M7.2.
- **Where:** `backend/app/api/opportunities.py`, `backend/app/services/opportunities.py`.

### M7.2 · Requirements from postings

#### T-251 · `opportunity_requirements` gets `kind`, `min_years` and `produced_by` (schema extension)
- **What:** a new migration (`a7c3e9d2b415`) adds `kind` (`skill` / `experience` / `qualification`, default `skill`), `min_years` (nullable float, experience rows only) and `produced_by` (`rules` / `single_agent` / `multi_agent`, default `rules`), each with a CHECK constraint. Experience and qualification rows have no `skill_id`.
- **Why:** M7.2 asks for experience and qualifications next to skills, and both System A and System C extract requirements, so each needs its own set to match with. One table with a `kind` keeps "what a posting asks for" in one place; the other option, a JSON column on `opportunities`, would need a second shape for the same idea and couldn't say which system wrote it.
- **Contract note:** this extends schema v1 (contract owner: Rasen). Decided under the autonomous-mode instruction; overturn it in review if you prefer another shape.
- **Where:** `backend/app/db/models/opportunities.py`, `backend/app/db/values.py` (`RequirementKind`), `backend/migrations/versions/2026_11_29-a7c3e9d2b415_requirement_kinds.py`, `docs/design/schema.md`.

#### T-252 · One result shape for both extractors: `PostingRequirements`
- **What:** `skills` (skill id, importance, raw_text), `experience` (importance, raw_text, `min_years` = the lowest number of years the text accepts, or null), `qualifications` (importance, raw_text). `raw_text` is always the posting's own words, never translated. It is also the Opportunity Agent's answer model, so the loop checks it (and its skill ids) directly.
- **Why:** the matchers (M7.3, M7.5) and the evaluation can then compare systems on the same data, and an explanation can quote the posting.
- **Where:** `backend/app/opportunities/requirements.py`.

#### T-253 · Rules: importance comes from the section; tools only in the missions are nice-to-have
- **What:** `find_requirements` sorts lines by the heading above them (`HEADINGS`: Required / Profile / « Profil recherché » → required; Nice to have / A plus / « Un plus » → nice-to-have, also written inline after a colon; You will / Missions → missions; before any heading → intro). Skills under required headings are required; everywhere else nice-to-have. A skill in two places keeps the higher importance. Experience and qualifications are read outside the missions; in the intro they count as required ("junior, 0 to 2 years" is usually there). The French degree "BUT" counts only in capitals.
- **Why:** the committed postings all use these headings (19 en, 14 fr). Treating mission tools as nice-to-have follows the match labels: only required skills decide a match (`eval/data/opportunities/README.md`). The Opportunity Agent's prompt uses the same rule, so the two systems differ in reading, not in policy.
- **Where:** `backend/app/skills/posting_finder.py`.
- **Watch out:** the rules carry the CV finder's known mistakes into postings ("U-Net" → .NET in o05, "communication bus" → communication in o09). Real postings with other headings will put everything in the intro (nice-to-have): add the heading to `HEADINGS`.

#### T-254 · Years of experience: the lowest number accepted; months alone don't count
- **What:** "0 to 2 years" → 0, "6 months to 2 years" → 0.5, "at least 1 year" / "a year of experience" → 1, "no previous experience" → 0, "a first experience with Spark" → experience with no number. A number of months on its own ("a 2-month internship", « stage de 4 à 6 mois ») is not experience.
- **Why:** the lower bound is what decides whether a student qualifies; the internship's length is about the job, not the person.
- **Where:** `experience_in` in `backend/app/skills/posting_finder.py`; the same rule is in the agent's prompt.

#### T-255 · The Opportunity Agent: posting in its context, the Profile Agent's checks, no golden examples yet
- **What:** the prompt is `docs/design/prompts/opportunity_agent.prompt.txt` (explained in `opportunity_agent.md`). The posting text and the skill list are in the task's context, so the agent uses no tool (its permission row still allows `get_opportunity`). The code checks every `raw_text` is in the posting, keeps broad areas only when named, cuts long text, and keeps one item per skill with the higher importance, with the same helpers as the Profile Agent (`quote_names`, `cut_long_quote`, made public in `app/agents/profile.py` for this).
- **Why:** passing the text keeps the agent testable without a database, like the Profile Agent. The checks are the ones that caught real model mistakes in M6.2.
- **Where:** `backend/app/agents/opportunity.py`, `backend/tests/agents/test_opportunity_agent.py`.
- **Watch out:** unlike the M6.1 prompts, this one wasn't reviewed with golden examples. The slice's "postings in any of the three languages" is en / fr only: there are no Arabic postings (D-030).

#### T-256 · `python -m app.opportunities.extract --system rules|agent` fills the table; failed agent runs keep the old rows
- **What:** `rules` runs `find_requirements` on every posting (instant). `agent` runs the Opportunity Agent once per posting, through the orchestrator (retries on an unavailable model or a bad answer) with the default run limits, in the posting's language, and saves through `save_requirements` (`app/services/opportunity_requirements.py`), which replaces that system's rows only. A posting whose run fails keeps its previous agent rows and is listed. No run log rows: postings are shared, not a user's run.
- **Why:** postings are shared data, extracted once rather than per user. Running the agent is a manual step because it costs LLM time.
- **Where:** `backend/app/opportunities/extract.py`, `backend/app/services/opportunity_requirements.py`, `CLAUDE.md` (Commands).
- **First live run (2026-11-29, local `qwen2.5:7b`):** 29 of 33 postings in 14 min (~26 s each); 4 runs failed (o11, o16, o04, o23: no valid answer after retries) and have no agent rows. The agent is clearly weaker than the rules here: 82 required skills against 147, 70 in common. It often leaves out the core stack (Laravel, Symfony, Django, Spark, AWS) and, despite the prompt, reads the internship's length as experience ("6-month" → `min_years` 0.5). Next step before the Matching Agent relies on it (M7.5): golden examples for this prompt and a run through `spikes/prompts/try_prompts.py`, or a stronger model.

#### T-257 · Reloading a posting whose text changed deletes its requirements
- **What:** `load_seed` deletes every system's requirements for a posting whose `description` changed; an unchanged posting keeps them.
- **Why:** they were extracted from the old text. Deleting is safer than keeping requirements the text no longer says; run the extract command again.
- **Where:** `backend/app/opportunities/seed.py`.

#### T-258 · `GET /opportunities/{id}` returns the requirements of every system
- **What:** the detail adds `requirements`: `kind`, `skill_id`, `importance`, `raw_text`, `min_years`, `produced_by`, grouped by system, then skills, experience, qualifications, required first. Empty until the extract command has run. Reading lives in `app/services/opportunities.py` (`requirements_of`), saving in `app/services/opportunity_requirements.py`.
- **Why:** T-250 promised requirements on the detail; the screen (M7.7) can pick the system it shows. Codes plus the posting's own words, no sentences.
- **Where:** `backend/app/api/opportunities.py`, `backend/app/services/opportunities.py`.

### M6.6 · Checkpoint: rules vs agents

#### T-259 · The "build profile" workflow's agent part runs without a database (`run_profile_agents`)
- **What:** steps 2-4 of the workflow (Profile Agent plan, merge with the rules' findings, Evidence Agent plan) moved into `run_profile_agents(sources, rule_findings, catalogue, llm=..., budget=..., language=..., run_id=...)`, which takes plain `AgentSource` values and returns the outcome, the evidence drafts and the judgements. The workflow reads the database, calls it, and saves as before.
- **Why:** the evaluation must run System C the same way the app does, on test profiles that aren't in a database (like the baseline, T-244). A copy of the workflow in `eval/` could drift from the app.
- **Where:** `backend/app/services/build_profile_workflow.py`. Behaviour unchanged: its tests pass as they were.

#### T-260 · `python -m eval.run --system agents`: System C's profile half, with cost and time in every report
- **What:** `agents` runs `run_profile_agents` on each test profile (CV + repos, the rules' findings for both, the Profile Agent on the CV, the Evidence Agent on every skill) and computes status and confidence with the app's rules. It needs a live model (`LLM_MODE=live`, `--only ollama|gemini`). Every report now has a `cost` part: money ($0, both models are free, D-034), seconds in total and per profile, and for `agents` the LLM calls, tokens and runs that failed. `multi` stays reserved for the whole System C (with matching, M9.1).
- **Why:** M6.6 compares accuracy, cost and time, and that needs the same scoring for both systems.
- **Where:** `backend/eval/agents.py`, `backend/eval/run.py`, `backend/tests/eval/test_agents.py`.
- **Watch out:** a run that fails or stops gives no skills, so that profile scores as all missed. That's a fair penalty (the user would get nothing), but it's listed separately so a failure isn't mistaken for bad judgement. A test checks that a model judging like the rules gives exactly the baseline's answer, so differences in the results come from the agents, not the plumbing.

#### T-267 · Checkpoint result: the agents get status right 88 % vs 73 %, but 4 of 17 runs failed
- **What:** `backend/eval/results/checkpoint-m6.md`. On the 13 profiles both finished: detection about equal (F1 94 % vs 96 %), status accuracy 88 % vs 73 % (French CVs 92 % vs 62 %), confidence 86 % vs 75 %. Cost: $0 for both; the agents take 168 s and ~19 LLM calls per profile on the local `qwen2.5:7b`. Four English runs failed, so on all 17 profiles the agents' recall is 68 %.
- **Why:** M6.6 asks where the agents help, where they hurt and what to change. Decision: **keep the agents**, and work on reliability first. The top change is to fall back to the rules' judgement when an Evidence Agent batch fails, instead of failing the whole run (a workflow change for its own slice).
- **Where:** `backend/eval/results/checkpoint-m6.md`, `agents.md`, `baseline.md`.
- **Watch out:** one run of one model. The "Providers" field of `agents.json` / `agents.md` was corrected by hand from "gemini,ollama" to `qwen2.5:7b`: the run used `--only ollama`, but the first version of the report printed the configured list. The code now prints the provider actually used.

### M7.3 · Rule-based matcher

#### T-261 · Match formula: status × confidence per skill, nice-to-have counts half, three lists
- **What:** each requirement gets `STATUS_VALUE[status] × CONFIDENCE_VALUE[confidence]` from the profile's best skill for it (assessed / demonstrated 1.0, claimed 0.7, unverified 0.3; high 1.0, medium 0.9, low 0.7), or 0 if it's missing. Score = the weighted average, with required skills weighing 1 and nice-to-have ones 0.5. Lists: `matched` (claimed or better, medium or high confidence), `to_strengthen` (unverified or low confidence: the localization term "à renforcer"), `missing`. Category: `strong` if every required skill is matched and the score is ≥ 0.7; `partial` if the score is ≥ 0.4; else `weak`.
- **Why:** it follows the match labels' rule ("every required skill backed at least as a claim; nice-to-haves never decide"), and work counts more than a claim, as in the evidence model. The numbers were set before running it on the labeled pairs and **not tuned on them**, since those pairs are also what we report on.
- **Where:** `backend/app/skills/posting_match.py`.
- **Watch out:** hidden skills must be left out by the caller (evidence model §8). Experience and qualifications aren't compared: System A doesn't know the person's years or year of study. They're passed on as `experience_asked` / `qualification_asked` items.

#### T-262 · A narrower skill covers a broader requirement, through the skill list's parent links
- **What:** a requirement is covered by the skill itself or by any skill below it (`relations.csv`: PostgreSQL → SQL → Databases), reported with `via`. Not the other way round: "Databases" on a CV doesn't cover a PostgreSQL requirement.
- **Why:** postings often ask for broad areas ("relational databases", "backend development") that a profile shows only through specific tools.
- **Where:** `_best_by_requirement` in `backend/app/skills/posting_match.py`.

#### T-263 · The explanation is a fixed list of codes with data
- **What:** `summary_<category>` (counts of matched and total required / nice-to-have skills), `required_missing`, `required_to_strengthen`, `required_matched`, `nice_matched`, `nice_missing` (each with `skill_ids`), `experience_asked` (`min_years`, `raw_text`), `qualification_asked` (`raw_text`). The frontend will translate them under `matches.explanation.<code>` (M7.7), with skill names from the skill list's three names.
- **Why:** the backend returns codes plus data, never sentences (CLAUDE.md, three languages). The format is ready to go in `matches.details` (M7.6).
- **Where:** `_explanation` in `backend/app/skills/posting_match.py`.

#### T-264 · Matching precision: "relevant" = `strong`; System A gets 100 % precision, 39 % recall
- **What:** `python -m eval.match --system baseline` runs System A end to end (rules profile, rules requirements, rules matcher) on the 57 labeled pairs and writes `eval/results/matching-baseline.{json,md}`. With `strong` counted as relevant: precision 100 % (12 of 12), recall 39 %, accuracy 67 %. With `strong` or `partial`: precision 82 %, recall 100 %.
- **Why:** M7.3 asks for precision; "strong" is what a user would read as "apply", so it is the prediction. Both views are written so the Matching Agent (M7.5) can be compared on either.
- **Where:** `backend/eval/match.py`, `backend/eval/results/matching-baseline.md`.
- **Watch out:** most relevant pairs land in `partial` for two reasons the rules can't see. First, alternatives: "PHP and an MVC framework (Symfony, or Laravel…)" makes both required, and "Django, Flask or FastAPI" makes all three required. Second, wrong requirements such as `communication` from "communication buses". The 7 not-relevant pairs called `partial` are level mismatches (a year of experience, second-year students) and near-misses, which a skills-only formula can't catch. Both are what the Matching Agent should improve.

### M7.4 · What a good match explanation looks like

#### T-265 · Match explanations: a fixed order, evidence for every skill, the category word instead of a score
- **What:** `docs/design/match-explanations.md`: category → one headline → required skills as matched / to strengthen / missing (each with its evidence or the posting's words) → level → nice-to-haves → one next step; about 120 words after the headline; status words that follow the status ("listed" for claimed, "shown" for demonstrated); a table of words to avoid (guarantees, chances, "ideal candidate", predictions about the recruiter, "don't apply"); a reviewer checklist.
- **Why:** M7.4's tasks. The users never see the score: a percentage looks more precise than the formula is (T-261), and the category word is already localized.
- **Where:** `docs/design/match-explanations.md`.

#### T-266 · The 5 examples are labeled evaluation pairs, each in one language (no Arabic copies)
- **What:** p01 × o01 (strong, en), p12 × o19 (strong with an "or" requirement, fr), p05 × o33 (borderline: the skills fit, the level doesn't, en), p17 × o31 (poor, fr), p08 × o11 (near-miss, Flutter vs Swift, en). Each gives the label's verdict, the ideal category, the facts the explanation must contain (what M7.5's tests check) and the ideal wording, with quotes copied from the test profiles and postings.
- **Why:** using labeled pairs lets M7.5 test the Matching Agent on data the evaluation already has. The slice asked for each example in English, French and Arabic. That conflicts with D-030 and the one-language rule (T-213): content is English or French, and one explanation has one language, so the Arabic and second-language copies were dropped.
- **Where:** `docs/design/match-explanations.md` §6.
- **Watch out:** `docs/research/findings.md` (the slice's "Read first") doesn't exist yet, because the interviews (M1.2) are still open. The guidelines should be checked against them later (§8). "Reviewed by the team" is still to do, so the issue stays open.

### M7.5 · Matching Agent

#### T-269 · Matching runs in three steps: the rules compare, the Evidence Agent re-checks, the Matching Agent explains
- **What:** `match_with_agents` (1) runs the rule-based matcher; (2) if a **required** skill is `to_strengthen`, runs a plan with one optional Evidence Agent step per such skill (at most 5; for a requirement covered by a narrower skill, that skill), and the new status and confidence replace the old ones, up or down; (3) runs the rules again and a plan with one optional Matching Agent step. Two plans, one budget (30 calls, 150k tokens, 300 s), one run id; `combine_plans` joins them for the run log.
- **Why:** the slice asks for the re-check "through the orchestrator". The orchestrator runs fixed plans, so the code picks which skills need a second look (the rules' weak required skills) instead of the Matching Agent asking for them mid-run. That keeps the run's length known in advance and costs one call per re-check.
- **Where:** `backend/app/services/matching_workflow.py`; `combine_plans` moved from `build_profile_workflow.py` to `backend/app/agents/runtime/orchestrator.py` so both workflows use it (no behaviour change).
- **Watch out:** no database yet. The Matching API (M7.6) reads the profile and the posting's saved requirements and saves the result.

#### T-270 · The Matching Agent starts from the rules' groups and may only move a skill down
- **What:** the context gives each requirement its rules group, status, `via` and its 3 strongest pieces of evidence (work before lists before context, `TYPE_STRENGTH`), plus the CV's education / experience / summary lines as `background` for the level. `check_answer` refuses an upgrade, an alternative that isn't a matched requirement **from the same posting line** (same `raw_text`, as in "Java or Python"), evidence that isn't one of the requirement's pieces, and `strong` with a required skill not covered or `level_fits: "no"`. Each change is listed in `corrections`.
- **Why:** the agent must never overstate (evidence model). Its value is what the rules can't read: alternatives, the level, soft requirements, and the sentences. The same-line rule is what makes "covered by an alternative" checkable without trusting the model.
- **Where:** `check_answer` in `backend/app/agents/matching.py`.
- **Watch out:** a matched requirement on the same line can still be named as an alternative when it isn't one (o31: `api-design` and `django` share "Python, avec un projet d'API web (Django, Flask ou FastAPI)"). Such a pair stays below `strong` anyway if Python itself is missing.

#### T-271 · The wording rules are checked in the answer model, so a bad answer is sent back once
- **What:** the headline, explanation and next step are refused if they contain a phrase from match-explanations.md §5 (English and French list, `AVOID`), a percentage, an evidence id or field name (`e12`, `rules_group`: internal words, guidelines §4), or more than 30 / 170 / 40 words. Text inside quotation marks ("…", “…”, « … », `…`) is skipped. The refusal is a pydantic validation error, so the LLM client's one repair round tells the model what to fix; still wrong, the step fails as an invalid answer (retryable).
- **Why:** the guidelines say "never imply a guarantee of being hired"; a prompt alone can't guarantee it. Skipping quotes keeps a CV's own words ("Expert in Python") from blocking an answer.
- **Where:** `wording_problems`, `MatchingAnswer` in `backend/app/agents/matching.py`.
- **Watch out:** a substring list can miss a paraphrase and can refuse an innocent word ("chance" in "by chance"). The limits leave room over the guidelines' 25 / ~120 words because French runs longer.

#### T-272 · A failed Matching Agent falls back to the rules' result
- **What:** the explanation step is optional. If it fails after its retries, the result is the rules' category and groups in the same shape, with `explained_by: "rules"`, no sentences, and the rules' codes in `rules_explanation` (T-263); the run ends `partial`. A failed re-check keeps the skill's old values.
- **Why:** same reason as issue #138: losing a whole match to one bad answer helps nobody, and the rules' result is still correct, only less helpful.
- **Where:** `rules_result` in `backend/app/agents/matching.py`; `match_with_agents`.

#### T-273 · The Matching Agent is evaluated on the same inputs as the rules
- **What:** `python -m eval.match --system agents --only ollama` gives both systems the rules' profile (with each skill's evidence: `match_skills`, built from `found_evidence` / `baseline_links`, split out of `run_baseline` without changing its output) and the rules' reading of the posting. Only the matching step differs. Results: `backend/eval/results/matching-agents.{json,md}`, with cost, re-checks, corrections and every explanation.
- **Why:** the slice asks for precision "next to the rule-based matcher's"; with the same inputs the difference is the Matching Agent's. The full System C (agents' profile, Opportunity Agent requirements) is M9's evaluation. Running the profile agents too would take ~50 minutes more.
- **Where:** `backend/eval/match.py`, `backend/eval/baseline.py`.
- **Results:** on qwen2.5:7b (local, $0), with `strong` counted as relevant: **precision 100 % (11 of 11), recall 35 %, accuracy 65 %**, next to the rules' 100 % / 39 % / 67 % (`matching-baseline.md`). With `strong` or `partial`: 72 % precision (rules 82 %), 100 % recall. 29 s and 1.6 calls a pair; 7 skills re-checked; 12 corrections (3 `strong` capped, 2 upgrades refused). 5 pairs fell back to the rules after their attempts all failed the wording check. A first run, before the evidence-id check (T-271), gave 100 % / 39 % with no fallbacks, but 15 explanations cited ids like "(e2)".
- **Watch out (what the explanations show):** on this 7B model the agent doesn't beat the rules. It moves as many pairs the right way as the wrong way (p09×o08 and p13×o21 up to strong, p01×o01 and p07×o17 down to partial). It rarely uses `covered_by_alternative` (p12×o19 stays partial with Symfony "missing"). 9 of 16 French explanations still use English labels ("Matched:"). p05×o33 says "you are a second-year student", which the profile doesn't support. The checks keep the facts and the category safe, but not the sentences. The next things to try: a stronger model (Gemini, or a paid API, D-005), and a sentence-level check of the background claims. Not done here, because the same approach has been tuned twice already.

### M7.6 · Matching API

#### T-274 · Rules match every posting at once; the agents match one posting in the background
- **What:** `POST /matches` runs System A against every posting that has rule requirements and answers with the saved list (instant). `POST /matches/{opportunity_id}/agent-run` starts System C for one posting as a background run (`match_opportunity`, M5.7 runner), answers 202 with the run id, and saves the match when the run succeeds. `GET /matches` and `GET /matches/{opportunity_id}` read the saved results. The workflow is built per request with the posting's id inside it (`match_opportunity_workflow(opportunity_id)`), so it isn't in `WORKFLOWS` and `POST /runs` can't start it.
- **Why:** the agents take ~30 s a posting on the local model (T-273), so all 33 at once would be a 15-minute run; the rules take milliseconds. Building the workflow per request gave it its parameter without changing `BackgroundRuns` or `POST /runs`.
- **Where:** `backend/app/api/matches.py`, `backend/app/services/matches.py`, `match_opportunity_workflow` in `backend/app/services/matching_workflow.py`.
- **Watch out:** "find internships" for every posting with the agents is M8.3's workflow. The one-run-per-user rule applies: an agent match can't start while a profile build is running (409 `run_already_active`).

#### T-275 · One saved shape for both systems; the latest result wins
- **What:** `matches.details` holds `explained_by` (agent / rules), `level_fits`, `skills` (each with `importance`, `group`, `evidence_id`, `via`, `alternative_id`, and the posting's `raw_text`), `headline` / `explanation` / `next_step` (agent) or `rules_explanation` codes (rules), `corrections` and `rechecked`. The rules' result is built with the same `rules_result` the Matching Agent falls back to (T-272). One row per user and posting (the table's unique key): matching again, with either system, replaces it.
- **Why:** the screens (M7.7) read one format whichever system made the match.
- **Where:** `save_match` in `backend/app/services/matches.py`.
- **Watch out:** running the rules after an agent match overwrites the agent's explanation. The list says which system made each match (`produced_by`).

#### T-276 · What goes into a match: visible, undisputed skills; each system's own requirements
- **What:** hidden and disputed skills are left out (evidence model §8). The rules use the rules' requirements; the agents use the Opportunity Agent's, or the rules' if the agent hasn't read the posting yet. A posting no system has read is skipped by `POST /matches` and refused by the agent run (409 `no_requirements`, translated in en / fr / ar). An Evidence Agent re-check during matching only counts for that match: the profile isn't changed.
- **Why:** the matcher must not use what the user hid or contested; the profile is only changed by building it (M4.5, M6.4).
- **Where:** `profile_for_matching`, `posting_for_matching` in `backend/app/services/matches.py`.
- **Watch out:** a hidden skill's requirement can still be covered by a narrower visible skill (hide Python, keep a Django project: Python is matched `via: "django"`, T-262). The guidelines also say a disputed skill should be *mentioned* as disputed; it's only left out for now.

#### T-277 · The detail looks up the cited evidence when it's read
- **What:** a saved match keeps evidence ids only. `GET /matches/{id}` reads those pieces (only the user's own) and returns each one's quote, type, language and source; a piece removed since then comes back as `null`. Skill names come from the skill list in en / fr / ar.
- **Why:** quotes aren't copied into another table, so deleting a source or the account removes them everywhere (M3.9).
- **Where:** `get_match` in `backend/app/services/matches.py`.

### M7.7 · Opportunities and match screens

#### T-278 · Two screens: the list of matches and one match; the layout follows the other pages
- **What:** `/matches` lists the saved matches (`GET /matches`) with the category word, "Required skills covered: X of Y", the agents' headline when there is one, and the top skills you have and to work on; **Match me with the postings** runs the rules (`POST /matches`). `/matches/:opportunityId` shows the category, who made the match (with the run link), **Why** (the agents' sentences, or the rules' codes translated), the level when the agents judged it, every skill in four groups (matched, covered by an alternative, to strengthen, missing; required first), and **Ask the AI agents** (`POST /matches/{id}/agent-run`, then the run page). A finished `match_opportunity` run links back to its match. New menu item **Opportunities**.
- **Why:** M7.7's tasks. No sketch exists (M2.7 is open), so, as for the skills and run screens, the layout follows the existing pages and match-explanations.md's order (category, reason, groups).
- **Where:** `frontend/src/pages/MatchesPage.tsx`, `frontend/src/pages/MatchPage.tsx`, `frontend/src/api/matches.ts`, `frontend/src/pages/RunPage.tsx`, `frontend/src/App.tsx`, `frontend/src/components/AccountMenu.tsx`, locales `matches.*`, `nav.matches`, `runs.workflow.match_opportunity`, `runs.see_match`.
- **Watch out:** the dashboard's "Opportunities" placeholder stays until M8.4 fills it. The screens weren't clicked through in a browser in this slice: they're tested with the fake backend, and the API they call was checked end to end with a test user.

#### T-279 · The rules' explanation codes become sentences on the screen; skill names follow the interface language
- **What:** each code in `rules_explanation` (T-263) has a sentence under `matches.explanation.<code>` in en / fr / ar; `skill_ids` become the skills' names in the interface language, joined with `Intl.ListFormat` ("Git, Docker and AWS", « Git, Docker et AWS », «Git وDocker وAWS»); the posting's words (`raw_text`) are shown after the sentence as a quote. The three `summary_*` sentences are the same (the category is already shown above). `useSkillNames` (new, `frontend/src/i18n/skillNames.ts`) picks names for the current language. The match detail API gives `via_names` so "Covered through PostgreSQL" is translated too.
- **Why:** the backend returns codes plus data, never sentences (CLAUDE.md). The agents' sentences come already written in the language of their run, so they're shown as they are, with `lang` and `dir="auto"`.
- **Where:** `RulesExplanation` in `frontend/src/pages/MatchPage.tsx`; `frontend/src/i18n/skillNames.ts`; `via_names` in `backend/app/services/matches.py`.
- **Watch out:** an agent's explanation written in French stays French if the user switches the interface to English; asking the agents again rewrites it in the new language.

#### T-280 · The category is a word with a coloured bar, never a number
- **What:** the category shows as its localized word with a coloured bar on its start side (`border-inline-start`), green / amber / grey. The score isn't shown anywhere.
- **Why:** match-explanations.md §2: a percentage looks more precise than the formula is. Logical properties keep the bar on the right in Arabic.
- **Where:** `.match-card`, `.match-category`, `.match-strong` / `-partial` / `-weak` in `frontend/src/index.css`.

### M8.1 · Gap analysis

#### T-281 · Gaps are a fixed rule over the match's groups, the same for every system
- **What:** `analyse_gaps` splits a match's skills into `missing`, `weak` (the screens' "to strengthen") and `satisfied` (matched, or covered by an alternative). Each list puts required skills first. Missing skills keep the posting's order; weak ones go weakest first (status × confidence, the matcher's value, T-261). `gaps()` gives one priority order across both: required missing, required weak, nice-to-have missing, nice-to-have weak, numbered from 1.
- **Why:** the slice asks for missing / weak / satisfied with required first. Required missing before required weak because a missing skill has no evidence at all, while a weak one has something to build on. The posting's order stands in for "how much the posting cares" since postings list their main skills first. A rule rather than an agent: the split is already in the match, so there's nothing for an LLM to judge, and Systems A and C get the same gaps from their matches.
- **Where:** `backend/app/skills/gaps.py`.
- **Watch out:** it imports `FinalSkill` from `app/agents/matching.py`, so a rules module depends on an agent module's model. Moving `FinalSkill` to a neutral place would be cleaner if anything else needs it.

#### T-282 · Gaps are saved with each match and returned by the match detail
- **What:** `save_match` runs the gap analysis and saves `gaps()` in `matches.gaps` (the column the schema kept for M8.1), each gap with the posting's words, and for a weak one its status, confidence and evidence. `GET /matches/{id}` returns them as `gaps`, with names in en / fr / ar. To make this possible, every match skill now carries its `status` and `confidence` (`FinalSkill`, from the matching context).
- **Why:** the Development Agent (M8.2) works from these gaps, and the report page (M8.4) shows them. Computing them once, when the match is saved, keeps them consistent with the match they came from.
- **Where:** `save_match`, `GapView`, `MatchDetail.gaps` in `backend/app/services/matches.py`; `FinalSkill` in `backend/app/agents/matching.py`; `Gap` in `frontend/src/api/matches.ts`.
- **Watch out:** matches saved before this change have no gaps until they're matched again (`POST /matches`). The match screen doesn't show the gaps yet (M8.4).

### M8.2 · Development Agent

#### T-283 · The agent chooses resource ids; links are copied from the list by the code
- **What:** the context gives each gap up to 4 candidate resources as `r<row>` ids with title, type and language, never a URL. The agent answers with ids; `check_recommendations` drops any id that isn't one of that gap's candidates (`resource_not_offered`) and copies title and URL from `resources.csv`. Text with a link, web address or domain name (`LINK`) is refused and sent back once. At most 3 resources per recommendation.
- **Why:** the slice's guardrail, "links only from the resources list, otherwise no link". With ids, a made-up or altered link can't reach the user, whatever the model writes.
- **Where:** `backend/app/agents/development.py`; `backend/app/skills/resources.py` (new: `read_resources`, `resources_for`).
- **Watch out:** the domain pattern is case-sensitive so "ASP.NET" or "Node.JS" aren't taken for links; a lowercase "something.com" in a project idea is refused even if harmless.

#### T-284 · Candidates: free first, the user's language first, English for Arabic; the 5 most important gaps
- **What:** `resources_for` orders a skill's resources free first, then the user's language, then English, then the file's order. Arabic users get English first (there are no Arabic resources, D-030). The agent gets at most 5 gaps (`MAX_GAPS`), in `gaps()` order (required missing, required weak, then nice-to-have).
- **Why:** "preferring resources in that language when the list has them" (the slice). Five gaps keep the prompt short for the local model; the most important ones are always in.
- **Where:** `resources_for` in `backend/app/skills/resources.py`; `development_context` in `backend/app/agents/development.py`.
- **Watch out:** resources are per skill, not per stack: "unit testing" for an iOS posting offers Python's unittest and pytest. Tagging resources with a stack would fix it; not done here.

#### T-285 · A gap the agent skips gets the rules' recommendation; tried live on qwen2.5:7b
- **What:** every gap given to the agent ends with a recommendation: the agent's, or, if it left the gap out, the rules' (its resources, no sentences, `written_by: "rules"`, correction `not_given`). `rules_recommendations` does the same for every gap when the agent fails (M8.3 will use it as the fallback). A skill id that isn't a gap is refused by the loop. Live try on the near-miss pair (p08 × o11): concrete projects for iOS, SwiftUI and Swift in English and in French, only listed links; the two nice-to-have gaps were skipped and got the rules' resources; one English attempt in three was an invalid answer.
- **Why:** "every recommendation names its gap" and the SPEC's "at least one concrete recommendation per missing required skill".
- **Where:** `check_recommendations`, `rules_recommendations` in `backend/app/agents/development.py`.
- **Watch out:** nothing saves recommendations yet (`matches.recommendations` stays empty): the "find internships" workflow (M8.3) runs the agent and saves them.

### M8.3 · "Find internships" workflow

#### T-286 · Rank with the rules, read the best 5, match and advise on the best 3
- **What:** the workflow first ranks every posting with the rules (no LLM: category, then score). The Opportunity Agent reads only the best `MAX_READS = 5` it hasn't read yet. Those 5 are ranked again with what it read, and the best `MAX_MATCHES = 3` go to the Evidence re-check and the Matching Agent (`match_with_agents`, M7.5), then the Development Agent. Run limits: 80 LLM calls, 600,000 tokens, 900 s.
- **Why:** with 33 postings, sending every one through every agent is ~200+ calls, far too slow on the local model (~5 s a call) and too much for a free tier. The cheap rules decide where the expensive agents look; the order of PROJECT_REPORT §5.2 (read → match → re-check → advise → report) is kept.
- **Where:** `find_internships`, `_ranked` in `backend/app/services/find_internships_workflow.py`.
- **Watch out:** a posting the rules rank low is never read or matched by the agents in this run, even if the agent would have found more in it. The report says how many were considered (`postings_considered`).

#### T-287 · The requirements the agent reads are saved for every user
- **What:** what the Opportunity Agent reads in a run is saved as the posting's `multi_agent` requirements, like `python -m app.opportunities.extract --system agent` does. Later runs, for any user, don't read that posting again. The agent gets the user's language (the slice: "the user's language is passed to every agent"), where the extract command passes the posting's.
- **Why:** a posting's requirements don't depend on who asks; reading it once saves calls on every later run.
- **Where:** `_run` and `posting_candidates` in `backend/app/services/find_internships_workflow.py`.
- **Watch out:** a user's run changes shared data (the posting's agent requirements). A posting the agent read but where it found nothing has no rows, so it looks unread and is read again next time.

#### T-288 · The report is the run's result; next steps are saved on each match
- **What:** the combined report (`InternshipReport`: the 3 matches strongest first, each with its gaps, next steps, re-checks and who did what) is saved as the run's `result`, read with `GET /runs/{id}`. Each match is also saved as the user's match (`save_match`, with the run's id), now with its `recommendations`, which `GET /matches/{id}` returns. `save_match` always replaces them, so a later rules match clears next steps that were about old gaps. Skill ids, not names, in the report: names come from the match endpoints.
- **Why:** one API call starts it (`POST /runs {"workflow": "find_internships"}`, M5.7) and the frontend already polls `GET /runs/{id}`, so no new endpoint was needed. Saving the matches too keeps the matches screen and the report the same.
- **Where:** `backend/app/services/find_internships_workflow.py`, `backend/app/services/workflows.py`, `save_match` / `MatchDetail` in `backend/app/services/matches.py`; types in `frontend/src/api/runs.ts` and `frontend/src/api/matches.ts`.
- **Watch out:** a run that stops on a limit saves nothing (no report, previous matches kept). The skills part of the M8.4 report page comes from `GET /skills`, not from this report.

#### T-289 · Step ids get a prefix per posting
- **What:** `match_with_agents` takes `step_prefix` (default empty, so M7.5's ids don't change); the workflow uses `m1_`, `m2_`, `m3_`, giving `m1_recheck_1`, `m2_explain`, ... Readings are `read_k`, advice `advise_k`.
- **Why:** three matches in one run would otherwise all have a step `explain`, and their results would overwrite each other when the plans are combined.
- **Where:** `backend/app/services/matching_workflow.py`.

#### T-290 · Tests answer by task with `RecordedAgents`
- **What:** a fake LLM in `backend/tests/fixtures/llm/recorded_agents.py` reads the task and context of each request and gives a fixed, valid answer for all four agents, in English or French; `fail_tasks` makes one agent's calls fail. The end-to-end test runs the real API, database and background runner with it, for a French user.
- **Why:** with up to ~26 calls whose order depends on the ranking, a scripted list of answers in order would break whenever the ranking changes. Live recordings (cassettes) from the local model would not be repeatable across prompt changes.
- **Where:** `backend/tests/fixtures/llm/recorded_agents.py`, `backend/tests/services/test_find_internships_workflow.py`, `backend/tests/api/test_find_internships.py`.
- **Watch out:** not tried live on qwen2.5:7b in this slice: the parts were (M7.5, M8.2), the whole workflow wasn't.

### M8.4 · Report page

#### T-291 · `GET /report`: the latest "Find internships" run, with skill names
- **What:** a read-only endpoint gives the caller's latest `find_internships` run (status, times, `agents_reached`) and, once it has succeeded, its report. Each gap, next step and re-check gets the skill's names in en / fr / ar, and each match gets the posting's details (organization, location, link). 404 `not_found` if never run. A posting deleted since the run is left out.
- **Why:** the page needs to find the latest run without knowing its id (there's no list of runs), and the report saved by M8.3 holds skill ids only. The backend sends names as data, like the matches endpoints do.
- **Where:** `backend/app/api/report.py`, `backend/app/services/report.py`, `skill_names` in `backend/app/services/matches.py`; `frontend/src/api/report.ts`.
- **Watch out:** the newest run wins even while it's running or after it failed, so the page shows its progress or why it ended rather than the previous report.

#### T-292 · Progress in four phases, from the agents reached so far
- **What:** while the run goes on, the page shows four phases: compare with every posting (rules), read the best postings (Opportunity Agent), match and check evidence (Evidence and Matching Agents), write next steps (Development Agent). The current phase is the latest one whose agent has had a task; earlier ones show as done. The page asks again every 2 s, like the run page.
- **Why:** the number of steps isn't known in advance (it depends on which postings are already read and which skills are weak), so a percentage would be a guess. Phases are honest and readable.
- **Where:** `PHASES`, `phaseStates` in `frontend/src/pages/ReportPage.tsx`.
- **Watch out:** when every top posting has already been read, the "read" phase is never current; it's shown as done once matching starts.

#### T-293 · Printing: the browser's own print, with link addresses written out
- **What:** **Print** calls `window.print()`. `@media print` hides the header and buttons, keeps each match on one page when it fits (`break-inside: avoid`), and prints each resource link's address after it. Resource links get `dir="auto"`, so in Arabic a Latin title and its address stay in reading order. Checked by printing the live report to PDF with headless Chrome in English and Arabic.
- **Why:** "print-friendly (including in Arabic)" at no cost and with no library. Without `dir="auto"`, the first Arabic PDF printed each address before its title, with the parentheses reversed.
- **Where:** `frontend/src/index.css` (Report section), `frontend/src/components/ReportBody.tsx`.

#### T-294 · Dashboard cards load their own data
- **What:** the three placeholder cards became `SkillsCard` (`GET /skills`), `MatchesCard` (`GET /matches`, top 3) and `NextStepsCard` (`GET /report`: the best match's first 3 next steps). Each loads separately and shows its own error, so one failing doesn't hide the others.
- **Where:** `frontend/src/components/DashboardSections.tsx`, `frontend/src/pages/HomePage.tsx`.
- **Watch out:** the agents' sentences on the dashboard and in the report are in the language of the run, not the current interface language. They're marked with `lang` and `dir="auto"`.

### M8.5 · Single-agent version (System B)

#### T-295 · System B's prompt is a header plus the four specialists' prompts, joined in code
- **What:** `SINGLE_PROMPT` = `docs/design/prompts/single_agent.prompt.txt` (what the combined job and answer are, ~400 words) followed by the Opportunity, Evidence, Matching and Development prompts, each under a "PART n" heading, read from their files at import.
- **Why:** "same instructions" can't drift: a change to a specialist's prompt reaches System B too. A test checks all four are in it unchanged.
- **Where:** `backend/app/agents/single.py`.
- **Watch out:** ~3,400 words of instructions. See T-298 for the context window that requires.

#### T-296 · Each part of B's answer goes through C's own checks, in C's order
- **What:** `check_single` runs `check_requirements` (fallback to the rules' reading if no skill is left), then `judge_skill` on re-checks of weak required skills only (at most 5, others ignored and listed), then the rules compare again and `check_answer`, then the gap analysis and `check_recommendations`. To share the code, three small public functions were added: `judge_skill` (evidence.py, now also used by the Evidence Agent's runner), `context_requirements` (matching.py) and `context_gaps` (development.py). A failed answer gives that posting the rules' result for every part (`rules_single_result`).
- **Why:** both systems get the same guardrails, so a difference in quality comes from the design, not from looser checks.
- **Where:** `backend/app/agents/single.py`, `backend/app/agents/evidence.py`, `backend/app/agents/matching.py`, `backend/app/agents/development.py`.

#### T-297 · B is a separate workflow with the same report; ranking and candidates are shared
- **What:** `find_internships_single` (system `single_agent`) is started with `POST /runs {"workflow": "find_internships_single"}`, writes the same `InternshipReport` as the run's result, and saves matches as `produced_by: "single_agent"`. `rank_postings` (made public) and `posting_candidates(session, system)` are shared with System C; B passes `rules`. The run screen names the workflow in en/fr/ar.
- **Where:** `backend/app/services/single_agent_workflow.py`, `backend/app/services/find_internships_workflow.py`, `backend/app/services/workflows.py`, `frontend/src/pages/RunPage.tsx`, locales `runs.workflow.find_internships_single`.
- **Watch out:** the Report page (M8.4) shows only System C's runs (`GET /report` reads `find_internships`). System B has no screen of its own: it exists to be measured (M9). B covers the "Find internships" job only; building the profile with one agent, needed for M9.1's extraction scores, isn't done yet.

#### T-298 · Ollama's context window grows with the request
- **What:** `num_ctx` is the smallest of 8k, 16k and 32k that holds the prompt (estimated at 3 characters a token) plus 2,048 tokens for the answer. Before, it was always 8k.
- **Why:** System B's request is ~12k tokens. With 8k, Ollama silently cut off the start of the prompt, which would have made B fail for a reason unrelated to its design. System C's requests (checked: the Opportunity Agent with the skill list) still get 8k, so C's speed and results don't change.
- **Where:** `context_window` in `backend/app/llm/providers/ollama.py`.
- **Watch out:** 16k uses more memory than 8k. It ran fine during the live try on the dev machine; a smaller GPU may fall back to the CPU and be slower.

### M8.6 · End-to-end tests

#### T-299 · One journey test through the real API, once per language, with recorded answers by task
- **What:** `tests/api/test_journey.py` goes sign-up → CV upload → GitHub import (with consent) → profile built by the agents → rules matches → "Find internships" → `GET /report` → the saved match, for en (English CV), fr (French CV) and ar (English CV: CVs are en/fr only). The database, API, background runner and every service are real. GitHub is the saved fake (M3.6). The LLM is `RecordedAgents`, which answers each agent's task in the user's language; it gained the Profile Agent's task (`find_skills`) and Arabic sentences. It runs in the existing CI job (`pytest`), so `.github/` is unchanged.
- **Why:** catches a break anywhere in the journey in one place. The by-task fake keeps it stable when prompts or rankings change (T-290). "Replay mode" here means recorded answers, not cassettes: cassettes are tied to exact prompts and would break at every prompt change.
- **Where:** `backend/tests/api/test_journey.py`, `backend/tests/fixtures/llm/recorded_agents.py`.
- **Watch out:** it checks the backend journey. The screens have their own tests (Vitest, with a fake backend); nothing drives a real browser in CI.

### M9.1 · Evaluation for all three systems

#### T-300 · One command, three parts: skills found, matching, operations
- **What:** `python -m eval.run --system baseline|single|multi|agents` now writes one report in three parts: skills found (as before), matching (precision@1, precision@2, strong precision) and operations (completion rate, failure rate, time, LLM calls, tokens, money, coordination overhead). The JSON report's keys changed: `total`, `by_language` and `profiles` moved under `extraction`, and `cost` became `operations`. `agents` is still System C's profile job alone (the M6 checkpoint); `multi` is the whole of System C.
- **Why:** M9.1 asks for one command per system with every metric of SPEC point 5, and the M9.2 runs read one file per run.
- **Where:** `backend/eval/run.py` (runs the jobs), `backend/eval/tables.py` (the markdown, split out to keep `run.py` short).
- **Watch out:** the committed `eval/results/agents.*` still have the old shape until `--system agents` is run again (it needs a live model, ~50 min). `--profiles p01,p12` runs a subset and writes `<system>-subset.*`, so a quick check never overwrites full results.

#### T-301 · A "job" is one workflow run for one profile, read from its `PlanResult`
- **What:** `JobRun` (eval/jobs.py) keeps a profile job's or matching job's ending, LLM calls, tokens, seconds, agent steps (steps that ran: `succeeded` or `failed`), failed steps and postings matched. `JobRun.of` reads these from the run's `PlanResult` and budget. Completion rate = jobs ending `succeeded` or `partial` / jobs. Failure rate = failed agent steps / agent steps (`–` for System A, which has none). Coordination overhead = agent steps, LLM calls, tokens and seconds per matched posting, for matching jobs only. C's overhead is its row minus B's, because B makes one step per posting by design.
- **Why:** completion and failure measure different things. A run that loses an optional step to the rules still completes (`partial`) but counts a failed step. Per-posting numbers make B and C comparable even if one finishes fewer postings. `eval/agents.py`'s `RunCost` became a `JobRun`, so both jobs are counted the same way.
- **Where:** `backend/eval/jobs.py`, `backend/eval/agents.py`.

#### T-302 · The systems' matching job is the app's own function, with fixed posting ids
- **What:** `RulesRanking`, `SingleRanking`, `MultiRanking` (eval/ranking.py) call `rank_postings`, `find_internships_single` and `find_internships`, each with its own run budget (`LIMITS`), the profile's language and no database. Test postings get a fixed UUID (`uuid5` of `skillgraph-eval:<id>`) so a report's matches map back to `o01`… B and C are ranked in their report's order (the agents' category, then the rules' score).
- **Why:** scoring the app's code, not a copy of it. Fixed ids keep runs comparable.
- **Where:** `backend/eval/ranking.py`.
- **Watch out:** System C's Opportunity Agent reads all 3–4 candidates (its limit is 5), so in the evaluation C reads before choosing for every profile.

#### T-303 · The M9.2/M9.3 runs use Gemini, then the local model, like the app; Ollama's one run is kept as a reference
- **What:** the three runs of B and C and the failure-recovery runs use the app's own provider list (D-034): Gemini first, the local model (qwen2.5:7b on Ollama) only for calls Gemini can't answer because it's over its limit. Each report's `answered_by` counts the calls each `provider:model` answered, in total and per profile, and each progress line shows them, so the write-up can say how much of a run the local model did.
- **Rasen's call (2026-12-02):** "if the gemini API hits its limits, we'll use the local model as a fallback", for testing as for the app. Trade-off accepted: a run with fallbacks mixes two models, and the local model's calls are much slower (minutes on the 6 GB GPU), so its profiles take longer and B's are more likely to hit the 15-minute limit. `answered_by` shows where that happened. The one full run of C made with qwen2.5:7b on Ollama is kept in `eval/results/ollama/runs/`, out of `final.md`.
- **Why:** Rasen's call (2026-12-02): on a 6 GB laptop GPU, qwen2.5:7b took about 6 minutes per profile for C, and B's long prompts sit near its 15-minute limit, so 3 runs of each would take about a day of the PC. Every run in `final.md` must use the same model, or the means and spreads compare models, not systems.
- **Where:** `backend/eval/results/runs/` (Gemini), `backend/eval/results/ollama/runs/multi-1.*` (qwen2.5:7b).
- **Model:** `gemini-3.5-flash-lite`, set in the run script (`GEMINI_MODEL`), not in the app's settings. On 2026-12-02 Google answered `gemini-3.8-flash` (the app's default), `gemini-3.7-flash` and `gemini-flash-latest` with 503 "high demand" on every try; `gemini-3.5-flash-lite` is the model Google names for new keys and answered at once. A fixed version, not a `-latest` alias, so it can't change between runs.
- **Watch out:** the free tier's daily quota may not cover a whole run in one day (C's Ollama run made 563 LLM calls); T-304 lets a run carry on the next day. The app itself still defaults to `gemini-3.8-flash`, then Ollama (D-034): if the eval shows `-lite` is good enough, switching the app's default is a one-line change in `app/config.py` and `.env.example`.

#### T-304 · A used-up quota stops the run instead of scoring as agent failures
- **What:** `QuotaWatch` (eval/quota.py) wraps the provider and counts rate-limit errors (`429`, after the HTTP layer's own retries). With the fallback list (T-303) this only happens when every provider is rate limited, which the local model never is: in practice it's for `--only gemini` runs. If a profile hit one, `eval.run` doesn't save that profile, prints how many it kept, and exits with code 2. The same command started later carries on from the checkpoint.
- **Why:** a quota is a limit of the account, not of the system being measured. Without this, every call after the quota ran out would fail and score as missed, and the failure rate would measure the free tier.
- **Where:** `backend/eval/quota.py`, `main` in `backend/eval/run.py`, `backend/tests/eval/test_quota.py`.
- **Watch out:** only `rate_limited` counts. Timeouts and server errors are real failures and stay in the results. The agents still see the error (and retry), so the profile is thrown away whole rather than half-measured.

#### T-305 · Paced LLM calls, with the waits left out of the times and run limits
- **What:** `eval.run --pace SECONDS` starts LLM calls at least that far apart (`QuotaWatch`, eval/quota.py). The run script uses `--pace 5`. The agents' run budgets and the jobs' timers use `QuotaWatch.clock()`, the time without those waits; the report's `pacing` says how long they were.
- **Why:** the first Gemini run stopped after 2 minutes on Gemini's per-minute limit: C's agents send calls in quick bursts. Leaving the waits in would push B's long jobs over its 15-minute limit and add a "time" C pays for more than B, so the time and overhead numbers would measure the free tier.
- **Where:** `backend/eval/quota.py`, `--pace` in `backend/eval/run.py`, the `clock` of `AgentSystem` (`eval/agents.py`) and of `SingleRanking`/`MultiRanking` (`eval/ranking.py`), `backend/tests/eval/test_quota.py`.
- **Watch out:** the free tier's daily limit for `gemini-3.5-flash-lite` is **500 requests per model per day** (Google's 429 answer, 2026-12-02); C's first run used it up at its ninth profile. 5 s is a guess at the free tier's per-minute limit; if runs still pause on it, raise it. The HTTP layer's own waits after a 429 aren't taken out of the clock (rare with pacing). The orchestrator's retry waits are part of the system and stay in.

#### T-306 · A provider that asks to wait is skipped until then (the fallback list)
- **What:** a 429 or 5xx error keeps the whole wait the provider asked for (`ProviderUnavailableError.retry_after`): the `Retry-After` header, or Gemini's `retryDelay` in the answer's body (`"60215s"`). The fallback list (`FallbackProvider`) then skips that provider until the wait is over and goes straight to the next one. An error with no wait changes nothing: the provider is asked again next time. The HTTP layer's own retry is unchanged (it still waits at most 30 s).
- **Why:** once Gemini's daily quota was used up, every call still asked Gemini first and sat through its retries (up to 3 × 30 s) before falling back to the local model, in the app as in the evaluation. That made each call minutes slower and pushed the agents' runs towards their time limits, for a request that couldn't succeed until the next day.
- **Where:** `backend/app/llm/errors.py`, `_asked_wait` in `backend/app/llm/providers/http.py`, `backend/app/llm/fallback.py`; tests in `backend/tests/llm/test_llm_providers.py` and `test_llm_fallback.py`.
- **Watch out:** the app builds one fallback list per workflow run, so each new run asks Gemini once before skipping it; the evaluation keeps one list for the whole process. Sharing it across runs would remove that one wait, but needs a list that lives as long as the app: not done.

### M10.1 · Hosting and deployment

#### T-307 · One address: the API under `/api`, the built website everywhere else
- **What:** `backend/app/web.py` (the production entry point, `uvicorn app.web:app`) mounts the API (`app.main`) at `/api` and answers every other path with a file of the built website (`WEB_DIR`, default `frontend/dist`) or its `index.html`. Development is unchanged (`app.main:app` and the Vite proxy).
- **Why:** the login cookie is SameSite=Lax (D-015) and needs the website and API on one origin; `/api` is the prefix the website already calls through the dev proxy, so the same build works in both. One service is also all Render's free plan gives.
- **Where:** `backend/app/web.py`, `web_dir` in `backend/app/config.py`, `backend/tests/test_web.py`.
- **Watch out:** a mounted app's startup hook doesn't run, so `web.py` runs the API's own (closing interrupted runs, D-035). The API's health check is `/api/health`; `/health` is the website's status page. Its docs are at `/api/docs`. Paths outside the website folder are never served (`is_relative_to`).

#### T-308 · One Docker image; database updated on every start
- **What:** a two-stage root `Dockerfile` (Node builds the website, then Python 3.12 with uv's locked dependencies, no dev tools), running as a non-root user. `docker/start.sh` runs `alembic upgrade head`, loads the skill list and postings, extracts the rules' requirements, then starts uvicorn as one process. `.dockerignore` keeps out `.env`, `backend/eval/data/private/` (real participants, D-013), results, tests and `docs/` except the agents' prompts (read at run time).
- **Why:** every step is safe to repeat, so a deploy needs no manual command, and Render, a teammate's laptop and the presentation run the same image.
- **Where:** `Dockerfile`, `docker/start.sh`, `.dockerignore`; the `app` service in `docker-compose.yml` (the laptop backup, reaching the laptop's Ollama at `host.docker.internal`).
- **Watch out:** checked by building the image and starting it on an empty PostgreSQL with `APP_ENV=prod` and no `.env`: tables, 245 skills and 33 postings loaded; sign-up, login cookie, CV upload and pages worked; a run with no usable AI provider ended `failed` cleanly. Not checked: Render itself and Neon (need Rasen's accounts), and a live Gemini call from the container (quota used up that day).

#### T-309 · `render.yaml` blueprint: Gemini only, `gemini-3.5-flash-lite`, 3 retries
- **What:** one free web service, health check `/api/health`, auto-deploy from `main`; `APP_ENV=prod`, `COOKIE_SECURE=true`, `SECRET_KEY` generated by Render, `LLM_PROVIDERS=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `GEMINI_RETRIES=3`. Secrets (`DATABASE_URL`, `GEMINI_API_KEY`, `GITHUB_TOKEN`) are typed in Render's dashboard (`sync: false`).
- **Why:** 512 MB has no room for Ollama (D-008). The `-lite` model answered all day when the default was overloaded. Without pacing, the agents' bursts can hit the per-minute limit; 3 retries with Gemini's own wait (T-306) ride over it.
- **Where:** `render.yaml`; setup steps in `docs/deploy.md`.
- **Watch out:** use Neon's **direct** connection string with `postgresql+psycopg://` (a pooled one can break psycopg's prepared statements). The app's Gemini key should be in its own Google project, so evaluation runs don't use up the demo's 500 daily requests.

#### T-310 · The Neon project is linked with Neon's CLI; the app keeps psycopg and the direct connection
- **What:** `neon init` (Neon CLI 9.12) linked the repo to project `orange-smoke-31123103`, branch `production`: `neon.ts` (Postgres only, the starter branch policy: new non-default branches expire after 7 days), a root `package.json` with `@neon/config` and `@neon/env` (needed by `neon.ts`), and `.neon` (the link, git-ignored). `neon deploy --no-env-pull` applied it (no changes needed). The app's code is unchanged: SQLAlchemy with psycopg 3 and `pool_pre_ping=True` (already in `app/db/session.py`), which is what Neon's SQLAlchemy guide recommends; Neon's serverless JavaScript driver doesn't apply to a Python server.
- **Why:** `--no-env-pull` because the CLI writes `DATABASE_URL` into `.env` when it exists, which would point local development and the evaluation at the online database. The direct connection (not `-pooler`), though Neon suggests pooled by default: one process with at most ~15 connections, migrations on every start (Neon advises direct for those), and pooled transaction mode can break psycopg's prepared statements.
- **Where:** `neon.ts`, `package.json`, `package-lock.json`, `.gitignore`, `.dockerignore` (keeps them and the root `node_modules` out of the image); `docs/deploy.md` step 1.
- **Watch out:** checked on 2026-12-02 by running the production image against Neon: migrations from empty, 245 skills, 33 postings and 342 requirements loaded; sign-up, login, CV upload and reading it back, postings, a website page, and account deletion all worked, and a direct query of Neon showed the rows. The test account was deleted afterwards (0 users). Neon's agent skills weren't installed: they need Node.js 22.20+, the machine has 22.11.

#### T-311 · When every provider rests for under a minute, the call waits instead of failing
- **What:** `FallbackProvider` (app/llm/fallback.py): before asking anyone, if every provider is resting (T-306) and the shortest rest ends within `SHORT_WAIT_SECONDS` (60 s), it sleeps until then and asks again. A longer rest (a used-up daily quota) still fails at once; while any provider can be asked, nothing waits.
- **Why:** found on the live Render site (2026-12-02): with Gemini as the only provider, one per-minute 429 made Gemini rest, and the Evidence Agent's next attempts failed in 1–2 ms each, so the whole profile run failed (`llm_unavailable` after 11 calls). Before T-306, those calls would have waited in the HTTP layer. T-306 was written with Ollama behind Gemini in mind.
- **Where:** `backend/app/llm/fallback.py`; tests in `backend/tests/llm/test_llm_fallback.py`.
- **Watch out:** a call can now take up to a minute longer when Gemini is the only provider. The agents' run time limits (5 minutes per job) still apply.

### M10.7 · Visual design system

#### T-312 · Three stylesheets: tokens, element defaults, components
- **What:** `frontend/src/styles/tokens.css` (custom properties: colours including the four evidence statuses and the three match categories, type scale, a 4 px spacing scale, radii, shadows, widths), `base.css` (how plain HTML looks: headings, links, visible keyboard focus, inputs, buttons, tables, progress), `components.css` (the page frame and header bar, `.primary` / `.danger` buttons, `.field` `.hint` `.form-error` `label.required`, `.card`, `.badge-<status>`, `.match-<category>`, `.alert-<kind>`, `.empty-state`, `.loading`, `.buttons`, `.stack`). `index.css` imports them first, then keeps each page's own layout rules (now on tokens).
- **Why:** one place per kind of thing. Element defaults give every screen the design before M10.8 touches it; components cover what plain HTML can't say (a status, a main action).
- **Where:** `frontend/src/styles/`, `frontend/src/index.css`.
- **Watch out:** the element defaults are inside `:where()`, so they have no specificity and any class wins (a page's `.skill-toggle` button stays unstyled). A plain `<button>` is the secondary style; the main action needs `className="primary"`. The required `*` is CSS (`label.required`), so a label's text stays the field's name for screen readers.

#### T-313 · Colours checked by a test; left/right properties refused by a test
- **What:** `frontend/src/styles/styles.test.ts` computes the WCAG contrast ratio of 23 text/background token pairs (each must be ≥ 4.5:1) and scans every `.css` file under `src/` for `margin|padding|border-left/right`, `left:`/`right:`, `text-align`/`float` left/right.
- **Why:** contrast is M9.5's accessibility check 4, and mirrored layouts are a project rule; a test catches both before a reviewer has to.
- **Where:** `frontend/src/styles/styles.test.ts`.
- **Watch out:** a new colour pair must be added to `PAIRS`, or it isn't checked. The left/right check was proven by planting a `margin-left` (it failed as it should).

#### T-314 · Page frame: skip link, brand, menu, language; style guide at /style-guide in development only
- **What:** `App.tsx` adds a "Skip to content" link (to `#content`, which wraps the pages), the SkillGraph name linking home, then the menu and the language switcher in a dark header bar. `StyleGuidePage` shows every component in the current language; its route exists only when `import.meta.env.DEV` (the built app has no `/style-guide`). New text: `nav.skip` and `style_guide.*` in en, fr and ar.
- **Why:** the skip link lets keyboard users jump past the menu (accessibility check 1); a style guide is where a design system is reviewed, in all three languages at once.
- **Where:** `frontend/src/App.tsx`, `frontend/src/pages/StyleGuidePage.tsx` (+ test), `frontend/src/locales/{en,fr,ar}.json`.
- **Watch out:** the style guide shows token names (`color-primary`…) as code, not translated text. Checked with headless Chrome screenshots in English and Arabic: the Arabic page mirrors fully (menu, badges, table, progress, alert stripes).

### M10.8 · Apply the design to every screen

#### T-315 · One rule per kind of message, applied to every screen
- **What:** the main action of each form or page is `button.primary` (log in / sign up, save, upload CV, allow GitHub, import, build profile, match, find internships, change password, ask the agents, save note); "Yes, delete" and "Yes, withdraw" are `button.danger`; everything else stays the secondary button. Waiting messages (`*.loading`, matching, building, reading, importing) get `.loading` (a spinner); done messages (saved, password changed, CV added, repositories imported, note saved) are `.alert.alert-success`; a page that fails to load shows `.alert.alert-error` (field errors keep `.form-error`); empty lists are `.empty-state`; each section (`.entry-section`), the login and sign-up form and the name/headline form are `.card`; skill groups carry their status colour on the heading (`.skill-group-<status>`).
- **Why:** the same kind of thing looks the same everywhere, which is what makes the design system pay off; the rules are mechanical, so a script applied them (66 lines in 20 files) and the diff is easy to check.
- **Where:** `frontend/src/pages/*.tsx`, `frontend/src/components/*.tsx`, page rules in `frontend/src/index.css`.
- **Watch out:** a button used as a toggle (`.skill-toggle`) must set its own alignment: the base button centres its content (that's how the skills list came out centred at first; the screenshots caught it).

#### T-316 · Typed text in a line is isolated; separators stay outside
- **What:** in a profile entry's line, " · " now sits between the title and the `dir="auto"` subtitle, not inside it. A test checks it.
- **Why:** in the Arabic interface, "Université de Lyon · Licence" showed as "· LicenceUniversité de Lyon": a separator inside an isolated Latin run is drawn at that run's far side.
- **Where:** `frontend/src/components/EntrySection.tsx`; test in `frontend/src/pages/ProfilePage.test.tsx`.
- **Watch out:** the same rule for any new line that mixes the interface's text with typed or quoted text: isolate the typed part (`dir="auto"` or `<bdi>`) and keep punctuation outside it.

#### T-317 · The required mark and the diploma hint
- **What:** the profile forms mark required fields with `label.required` (CSS adds the `*`) instead of a hidden `*` span. The education form shows `profile.education.diploma_hint` (en, fr, ar): a degree counts as evidence once a diploma backs it, coming later (D-033, M12.2).
- **Why:** one way to mark a required field across the app; and Rasen asked, on seeing the plain Degree field, where documents would go.
- **Where:** `frontend/src/components/EntryForm.tsx`, `frontend/src/locales/*.json`, tests in `frontend/src/pages/ProfilePage.test.tsx`.

#### T-318 · Screens checked with headless Chrome; screenshots kept in docs/qa
- **What:** each logged-in screen was captured with headless Chrome driven over its DevTools protocol (a throwaway Node script, outside the repo), with a test account on the local backend, in English and Arabic at 1280 px and in French at phone width (390 px). The Arabic and phone shots are in `docs/qa/screenshots/m10.8/`.
- **Why:** the slice asks for before/after screenshots; the "before" is the browser's default look (Rasen's screenshot of the education form, 2026-12-02).
- **Where:** `docs/qa/screenshots/m10.8/`.
- **Watch out:** the language of a logged-in screenshot follows the account's saved language, not the browser's (USER_GUIDE §2). Not checked by this: a screen reader and Lighthouse scores (`docs/qa/09-accessibility.md`), which need a person.

### M10.2 · Privacy and security check

#### T-319 · Failed logins are limited in memory, per email and per address
- **What:** `FailureLimiter` (app/auth/rate_limit.py) counts failures per key in a sliding window, with a lock. `POST /auth/login` checks two keys before checking the password: the email (5 failures in 15 minutes) and the client address (30). Over either, it answers 429 `too_many_attempts` with `Retry-After` (seconds until the oldest failure leaves the window), even for the right password. A wrong password, or an unknown email, counts against both; a success clears the email's count. Limits are settings (`LOGIN_MAX_FAILURES`, `LOGIN_MAX_FAILURES_PER_ADDRESS`, `LOGIN_WINDOW_SECONDS`).
- **Why:** the demo is public, and without a limit a password can be guessed as fast as the server answers. Per email stops guessing one account; per address stops trying one password on many. An unknown email is limited the same way, so the limit doesn't reveal which emails have an account. In memory and no new library, because the API is one process (D-035).
- **Where:** `backend/app/auth/rate_limit.py`, `login` in `backend/app/api/auth.py`, settings in `backend/app/config.py` and `.env.example`, `errors.too_many_attempts` in the three locale files; tests in `backend/tests/auth/test_rate_limit.py` and `backend/tests/api/test_auth.py`; `tests/conftest.py` resets the limiter for every test.
- **Watch out:** a restart forgets the counts (fine for slowing guesses). The address is right only behind a proxy that sets `X-Forwarded-For` with uvicorn's `--proxy-headers` (docker/start.sh does); several students on one school network share an address, hence the higher limit of 30. Signing up, changing the password and deleting the account aren't limited (the last two need a login already).

#### T-320 · Dependency audit: pip-audit and npm audit, run as one-off tools
- **What:** `uvx pip-audit` on `uv export --no-dev` (114 backend packages) and `npm audit` (frontend, root): no known vulnerabilities in anything shipped. One critical advisory in a development tool (`cross-spawn` 7.0.6 under ESLint, argument injection on Windows) was fixed by `npm audit fix` (7.1.2, lock file only).
- **Why:** the M10.2 checklist; tools run with `uvx` / `npm` add nothing to the project.
- **Where:** `frontend/package-lock.json`. Re-run before each deploy: `cd backend && uv export --frozen --no-dev --no-hashes --format requirements-txt > /tmp/r.txt && uvx pip-audit -r /tmp/r.txt`, and `cd frontend && npm audit`.

### M10.3 · Demo data and script

#### T-321 · Demo personas are evaluation test profiles; prepared accounts are the recorded run
- **What:** three personas from the made-up test profiles: A = p07 (English, DevOps: 3 strong matches), B = p12 (French, web/PHP: 1 strong, 2 partial; shown in the Arabic interface), C = p08 (English, mobile: 1 partial, the gaps story). `scripts/demo_cvs.py` writes their CVs as Word files in `docs/demo/cvs/`. `docs/demo/script.md` has the timed path, what to say, and a fallback per step. The "fallback recording" is three accounts prepared the day before with finished agent runs (their run pages replay every step), then the laptop backup, a screen video, and the M10.8 screenshots.
- **Why:** outcomes already measured by the evaluation, no real person's data, CVs only in English and French (Arabic is interface-only). A prepared account shows real results even when Gemini is out of requests, which a cassette replay couldn't guarantee on the live site.
- **Where:** `scripts/demo_cvs.py`, `docs/demo/`.
- **Watch out:** rehearsed through the API on 2026-12-04 (rules path: the results in the script's table). Still to do by a person: the full rehearsal on the live site with the AI agents, and the screen video.

### M4.11 · Typed experience as evidence

#### T-322 · Typed experience is a `manual_experience` source, like typed projects
- **What:** Rasen's choice (2026-12-04, "mirror projects"): `SourceKind` gains `manual_experience`; `sources.experience_id` (FK `experience.id`, unique, ON DELETE CASCADE) with a check that it's set exactly for that kind; migration `eff4b6682553` (autogenerate missed the two CHECK constraints, written by hand; its downgrade deletes typed-experience sources first). `app/skills/experience_finder.py` finds skills in the role and each description sentence as `cv_experience` findings located `{"typed": true, "experience_id", "field", "line"}`; `app/services/experience_evidence.py` saves them; `app/services/manual_experience.py` keeps the source in sync on add, edit and delete and rebuilds the skills (the experience endpoints use it). The AI-agent build passes its rule findings to the Evidence Agents, like a repo's.
- **Why:** D-033: an internship's description is often the only evidence of work done for an employer, and the same words already count on a CV. Same evidence type, so the rules, the agents and the Matching Agent's strength order treat it exactly like CV experience.
- **Where:** the files above, `backend/app/db/values.py`, `backend/app/db/models/sources.py`, `_find_evidence` in `backend/app/services/skill_profile.py`, `_Inputs` in `backend/app/services/build_profile_workflow.py`, `backend/app/api/experience.py`; the "Your experience" label in `frontend/src/components/SkillCard.tsx` and the locales; tests in `backend/tests/api/test_experience_evidence.py`, `backend/tests/services/test_build_profile_workflow.py`, `frontend/src/pages/SkillsPage.test.tsx`.
- **Watch out:** without the `_Inputs` branch, an AI-agent rebuild dropped every skill only typed experience backed (the new workflow test caught it). Typed experience isn't sent to the Profile Agent, so the agents can't find skills in it that the rules miss; only the rules' findings are judged.

### M9.6 · Language and right-to-left review

#### T-323 · A test checks the three translation files
- **What:** `frontend/src/locales/locales.test.ts` checks that fr.json and ar.json have exactly en.json's keys, that each translation keeps the English text's `{{placeholders}}`, and that no text is empty or contains control characters. It also checks the typography: French has a narrow no-break space (U+202F) before `? ! ; :`, and Arabic uses «، ؛ ؟» rather than `, ; ?` (placeholders and links are ignored).
- **Why:** the review found 18 French texts with an ordinary space before `:`, all added after M2.8. Until now these rules (localization.md §1 and §3) were only checked by eye.
- **Where:** `frontend/src/locales/locales.test.ts`.
- **Watch out:** a new French text written with a plain space before `:` fails `npm test`. Use U+202F. When editing the JSON by script on this machine, write the character itself, not the escape `\u202f`: Git Bash heredocs and the editing tools turned escapes into other characters during this slice.

#### T-324 · The run screen names skills in the interface language
- **What:** a "build_profile" run's result stores skill ids. The run screen now looks up their names in the interface language from the user's skills (`GET /skills`) and joins them the way the language lists things (`Intl.ListFormat`: "A and B", « A et B », «A وB»). Skills that are no longer in the profile, i.e. the "removed" ones, keep their id. The failed steps' ids are joined the same way and stay codes, like the task codes in the timeline.
- **Why:** the screen showed raw ids joined by an English comma in every language. Looking names up on the screen avoids changing the stored run result or the runs API (a contract).
- **Where:** `useProfileSkillNames` and `Changes` in `frontend/src/pages/RunPage.tsx`.
- **Watch out:** until `GET /skills` answers, or if it fails, the ids are shown. Two existing test expectations changed from "docker, python" to "docker and python" (and "questionable and advice") because of the list format.

#### T-325 · Wording follows the term list; Arabic doesn't give orders
- **What:** French "Offres" for *opportunities* became « Opportunités » (four labels), and "un plus" for *nice to have* became « souhaitée », as in the term list. In Arabic, *nice to have* is «مرغوب فيها» (was «إضافية» / «ميزة إضافية»), and nine texts that used a masculine imperative (انتظر، حاول، اعثر، انتقل، اطّلع، أضف…) now use «يرجى» + verbal noun or an impersonal form (localization.md §3). The upload progress is read out with the language's percent format (`50 %` in French).
- **Why:** localization.md says a word that differs from the term list is a bug, and that Arabic shouldn't assume the user's gender.
- **Where:** `frontend/src/locales/fr.json`, `ar.json`; `frontend/src/components/CvUpload.tsx`.
- **Watch out:** this is Claude's review. A fluent French speaker and a fluent Arabic speaker on the team still need to read the screens once (localization.md §5). Agent text problems found in the live check are filed as #141 (English skill names inside fr/ar text, Arabic imperatives) and #142 (no `lang` on the Evidence Agent's sentence). #141 waits until the M9.2/M9.3 runs end, because changing a prompt or context during the runs would make them inconsistent with each other.

### M11.4 · Assessment tables and API

#### T-326 · Four assessment tables; questions hold both languages as columns; one open attempt at a time
- **What:** `assessments` (one per skill and format), `assessment_questions` (`prompt_en`/`prompt_fr`, `options_en`/`options_fr` as JSON lists, `explanation_en`/`explanation_fr`, `correct_option` = 0-based index), `assessment_attempts` (personal: user, content language, server `started_at`/`deadline_at`, then `finished_at`, `score`, `passed`, `incomplete`) and `assessment_answers` (the drawn questions of an attempt, in screen order, with the chosen option once graded). A partial unique index allows at most one open attempt per user and assessment. Attempts and answers are deleted with the user; a question or assessment that attempts used can't be deleted (RESTRICT), so old results stay readable.
- **Why:** separate en/fr columns make "every question has both versions" a database rule (NOT NULL, same number of options, a valid answer index), which M11.3's bank needs. Storing the draw as answer rows at start means the server, not the browser, decides which questions belong to an attempt.
- **Where:** `backend/app/db/models/assessments.py`, migration `2026_12_05-ef96bf7f60a1_assessment_tables.py`, `docs/design/schema.md`.
- **Watch out:** nothing loads questions yet. Until M11.3 adds the bank and its loader, the list is empty outside the tests.

#### T-327 · The answer key never leaves the service; a result says only whether the chosen option was right
- **What:** responses never contain `correct_option`. Before grading, a question has its prompt and options only. After grading, each question adds the student's `chosen_option`, `correct` (true/false) and the explanation in the content language. A test checks every response of a full attempt.
- **Why:** the slice's rule ("the answer key never appears in any response") and the cheating limits of assessments.md §4: sending the right option after each attempt would let students build the key over a few attempts. The explanation is still shown (§2), because students should learn from a result. Writers of explanations (M11.3) should explain the idea, not just say "the answer is B".
- **Where:** `backend/app/services/assessments.py` (`AttemptQuestion`, `_view`).

#### T-328 · A 5-second grace after the deadline
- **What:** a submission received up to 5 seconds after `deadline_at` still counts as in time.
- **Why:** the screen's timer stops at the real deadline, but the request still has to travel to the server. Without a grace, a student who pressed "submit" at 0:01 could be graded incomplete. 5 seconds is too short to look anything up.
- **Where:** `backend/app/assessments/rules.py` (`SUBMIT_GRACE`).

#### T-329 · Attempts that run out of time are closed when next read, not by a background job
- **What:** an open attempt past its deadline (plus grace) is closed as incomplete (score 0, finished at the deadline) the next time the list, start or get endpoint reads it.
- **Why:** nothing needs the result before someone reads it, and a scheduler would be a new moving part (D-035 keeps the backend one process). The result is the same either way.
- **Where:** `backend/app/services/assessments.py` (`_close_if_expired`).
- **Watch out:** M11.8 (evidence from results) has to close expired attempts the same way before reading them, or call these functions.

#### T-330 · A late submission is stored, then refused with `assessment_expired`
- **What:** answers that arrive after the time are graded and stored (so the score is visible) but the attempt is marked incomplete and not passed; the API commits that and then answers 409 `assessment_expired`. Starting while an attempt is open gives back that attempt (200, same questions, same language) instead of an error.
- **Why:** the design lists `assessment_expired` as the error for "submitted after the time", but the attempt must still end, or it would stay open. Giving back the open attempt makes a page reload safe.
- **Where:** `backend/app/api/assessments.py`, `backend/app/services/assessments.py`.

#### T-331 · Quiz rules as constants; only quizzes are served; questions drawn with `SystemRandom`, easy first
- **What:** the D-020 numbers (6 questions as 2/2/2, 90 s each, 5 to pass, 24 h wait, 3 attempts in a rolling 30 days counted by start time) live in `app/assessments/rules.py`. The list and start endpoints serve only `quiz` rows until M11.6 adds practical tasks. Questions are drawn with `random.SystemRandom` and shown easy, medium, hard. When both the wait and the 30-day limit apply, `next_attempt_at` is the later of the two and the error is `attempt_limit_reached`.
- **Why:** one place to read the rules; draws that can't be predicted from earlier draws; a gentle start for the student.
- **Where:** `backend/app/assessments/rules.py`, `backend/app/services/assessments.py`.

### M11.2 · How to run students' code safely

#### T-332 · The spike's task, reader and recordings live in `spikes/code_execution/`; repos under `skillgraph-team` with a `spike-` prefix
- **What:** `template/` is the task template (a `slugify` task, 5 tests, the check workflow); `submissions/` holds the passing, failing and edited-tests solutions; `read_result.py` reads a result with the standard library only; `recordings/` keeps the GitHub API answers. On GitHub: `skillgraph-team/spike-task-slugify` (template) and three `spike-submission-*` repos, all public.
- **Why:** no new dependency, and recorded answers let M11.6 test without the network. The org is where real task templates will live.
- **Where:** `spikes/code_execution/`, `docs/spikes/code-execution.md`.
- **Watch out:** the four spike repos can be deleted once M11.6 has its own templates and tests.

#### T-333 · A submission counts only if every file except `solution.py` has the template's git blob hash
- **What:** the reader compares the file tree of the latest commit with the template's tree; any changed, added or removed file other than `solution.py` gives `files_changed`. The workflow also requires a JUnit report with exactly the expected number of tests passed.
- **Why:** the student owns the repo, so they can edit tests or workflows; the spike's edited-tests submission got a green run from GitHub. Comparing hashes uses the tree we fetch anyway (no extra calls) and catches every edit.
- **Where:** `spikes/code_execution/read_result.py` (`changed_files`), `template/.github/workflows/skillgraph-check.yml`.
- **Watch out:** line endings change the hash. A Windows student whose git converts to CRLF could fail without cheating. M11.6 decides between a clear instruction and normalizing before comparing.

### M11.3 · Question bank format and first questions

#### T-334 · Question banks are JSON files, one per skill; database ids come from the file ids (UUID v5)
- **What:** `backend/app/assessments/data/<skill_id>.json` holds the skill's questions, each with a permanent `id` (`python-001`), a difficulty, a 0-based `answer`, and `en` and `fr` versions (prompt, options in the same order, explanation). `app/assessments/bank.py` checks the files and loads them. Each question's database id is `uuid5(fixed namespace, id)`.
- **Why:** JSON needs no new dependency, and one file per skill is easy to paste into a chatbot or review on its own. Deriving the database id from the file id means editing a question updates it in place, and reloading never breaks the attempts that drew it, with no new column or migration.
- **Where:** `backend/app/assessments/bank.py`, `backend/app/assessments/data/README.md`.
- **Watch out:** never rename a question's `id` or change `ID_NAMESPACE`: the database would see new questions. Removing a question that an attempt drew is refused (`QuestionInUseError`), like removing a skill that's in use (T-055).

#### T-335 · The check: both languages, a possible answer key, no duplicates, enough questions per level
- **What:** `check_bank` lists every problem with its file:
  - a missing `en` or `fr` version;
  - a missing answer, or an answer that isn't one of the options;
  - a different number of options in `en` and `fr`, or two identical options;
  - a duplicate question (same prompt, ignoring case and spacing) or a reused `id`;
  - an untranslated explanation;
  - a skill not in `skills.csv`;
  - fewer than 8 questions, or fewer than the draw needs per level.
  
  A data test runs it on the real files. Another checks that no answer position holds 40 % of the answers.
- **Why:** the slice's "Done when". A wrong answer key would mark people "assessed" for the wrong reasons.
- **Where:** `backend/app/assessments/bank.py`, `backend/tests/assessments/`.

#### T-336 · 20 skills × 9 questions (3 per level), written by Claude; human review deferred
- **What:** the 20 skills asked for by the most curated postings (rule above, in the data README), 9 original questions each, in English and French. Rasen decided on 2026-12-05 that the review by a second member and a fluent French speaker comes later.
- **Why:** 9 questions (3 per level) instead of the minimum 8 give two attempts different draws more often. Writing them now unblocks the quiz screens (M11.5) and assessment evidence (M11.8).
- **Where:** `backend/app/assessments/data/`, the "Review status" section of its README.
- **Watch out:** until the review, a passed quiz rests on unreviewed answer keys. The review is tracked in #143.

#### T-337 · The Docker start script loads the question bank on every start
- **What:** step 4/5 of `docker/start.sh` runs `python -m app.assessments.bank` after the postings.
- **Why:** like the skill list and postings, the deployed database then matches the files without a manual step. Loading is safe to repeat.
- **Where:** `docker/start.sh`; command in CLAUDE.md.
- **Watch out:** a bank file that fails the check, or a removed question that attempts drew, stops the start, like a broken skill list does. The tests catch the first case before a deploy.

### M11.8 · Self-test results as evidence

#### T-338 · Self-test attempts are re-read like a source: one `self_test` source per assessment, rebuilt from the attempts table
- **What:** the first finished attempt at an assessment creates a `sources` row of kind `self_test` (`details.assessment_id`). Its "finder", `self_test_findings`, reads the user's finished attempts and gives one `self_test` finding each: quote `Quiz 5/6`, location with the attempt's facts, language = the content language. `build_profile` (System A) runs it like the CV and repo finders, so a rebuild recreates the same evidence instead of losing it.
- **Why:** `build_profile` replaces every source's evidence each time. Treating attempts as one more stored input keeps "the same inputs give the same profile" and needs no special case in the linking code. One source per assessment makes a repeated quiz count once for confidence (assessments.md §5).
- **Where:** `backend/app/services/self_test_evidence.py`, `skill_profile._find_evidence`, migration `2026_12_06-f5bbc8d15a21`.

#### T-339 · A finished attempt rebuilds the profile with the rules, like saving a typed project
- **What:** when an attempt finishes (submitted, late, or closed after its time ran out), `record_self_test` makes sure the source exists and runs `build_profile`.
- **Why:** the result should show on the profile at once, and typed projects already work this way (M4.10).
- **Where:** `backend/app/services/assessments.py` (`submit_attempt`, `get_attempt`, `_attempts`).
- **Watch out:** like a typed project, this replaces an agent-built profile (System C) with the rules' version (`produced_by` becomes `rules`) until the next agent build.

#### T-340 · No agent ever judges self-test or assessment evidence
- **What:** System C adds self-test findings to the rules' findings (so its save step keeps them), but never sends them to the Evidence Agent: `RULES_ONLY_TYPES` pieces are judged by `judge` and added to the agent's links. The matching code doesn't show them to the Matching or single agent either; the skill's status already counts them.
- **Why:** D-040 (and D-020 before it): a result is judged by the result alone. An agent could otherwise turn a failed quiz into support.
- **Where:** `backend/app/services/build_profile_workflow.py` (`RULES_ONLY_TYPES`), `backend/app/services/matches.py`.

#### T-341 · A self-test that isn't a pass is still linked to its skill
- **What:** every finished attempt is linked to the assessment's skill, weak when it isn't a pass. If the student had no other evidence for that skill, the skill appears as **unverified · low** with the reason "Self-test not passed".
- **Why:** the evidence model's rule: every link is stored and explained, and weak links never lower anything. Hiding failed attempts would make the profile less honest.
- **Where:** `backend/app/services/self_test_evidence.py`.
- **Watch out:** the student can hide such a skill (the usual correction). If students find this off-putting, a later change could link non-passing attempts only to skills that have other evidence.

### M11.5 · Quiz screens

#### T-342 · The self-test is its own page, linked from every skill
- **What:** `/skills/:skillId/self-test` holds the rules, the questions and the result. Every opened skill card has **Take a self-test**. The page says when the skill has no quiz, rather than the card checking first.
- **Why:** checking each skill's quiz from the card would mean one request per skill on the skills screen. The skill's name travels in the link's state; opened directly, the page shows the skill id.
- **Where:** `frontend/src/pages/SelfTestPage.tsx`, `components/SkillCard.tsx`, `App.tsx`.
- **Watch out:** for the ~225 skills without a quiz, the link leads to "no self-test yet". When M11.10 recommends self-tests, a list endpoint can tell the card which skills have one.

#### T-343 · All six questions on one page, as native radio groups; interface labels outside the content's language
- **What:** each question is a `<fieldset>` whose legend ("Question 2 of 6") is in the interface language. Its prompt and options sit in a block with `lang` set to the content language and `dir="ltr"`. One "Submit my answers" button.
- **Why:** native radios give keyboard use (Tab, arrow keys) and screen-reader grouping with no extra code. Keeping interface words outside the `lang="fr"` block means Arabic labels stay right to left while French or English questions read left to right.
- **Where:** `frontend/src/components/QuizForm.tsx`, `QuizResult.tsx`.

#### T-344 · The timer corrects for the computer's clock once, and sends the answers at zero
- **What:** the gap between `server_now` and the computer's clock is measured when the attempt arrives. The countdown to `deadline_at` uses it, and at zero the form submits whatever was answered. If the server answers `assessment_expired`, the page reads the attempt back and shows its result with "Time's up".
- **Why:** the server's deadline is the one that counts (M11.4). Correcting once keeps a wrong computer clock from showing the wrong time.
- **Where:** `frontend/src/components/QuizForm.tsx`, `pages/SelfTestPage.tsx`.

#### T-345 · Question text is plain text with backticks for code; a 20-line component renders it, no Markdown library
- **What:** `QuizText` turns `` `x` `` into `<code>` and ```` ``` ```` blocks into `<pre>` (always left to right); line breaks are kept.
- **Why:** that's all the question bank format uses (M11.3). A Markdown library would be a new dependency, and could render HTML from data.
- **Where:** `frontend/src/components/QuizText.tsx`.

### M11.10 · Self-tests in matching and recommendations

#### T-346 · A next step's self-test is looked up when the report is read, not written by an agent
- **What:** each next step in the report (`GET /report`) and a match's detail (`GET /matches/{id}`) gets `self_test_id`: the skill's quiz when its bank can start one and the user hasn't passed it, else null. The report shows "Practise with this skill's self-test", linking to its page.
- **Why:** taken from the database each time it's read, so it can never name a quiz that doesn't exist, and a quiz added or passed later shows up at once. The agents' prompts and contexts don't change, so the recorded answers that the tests and evaluation replay (whose file names come from the request) stay valid.
- **Where:** `backend/app/services/assessments.py` (`recommendable_self_tests`), `services/report.py`, `services/matches.py`, `frontend/src/components/ReportBody.tsx`.
- **Watch out:** the Development Agent's sentences don't mention the self-test; the link sits under them. Asking the agent to mention it would change its prompt and need new recordings.

#### T-347 · Matching treats a self-test through the skill's status only
- **What:** no change to the rule-based matcher or the Matching Agent's input. A passed self-test makes a skill claimed (M11.8), which the matcher already counts like a CV claim; `assessed` already has the top value. Tests pin both down. The Matching and single agents don't see self-test evidence (T-340), only the status it gives.
- **Why:** D-040 makes a self-test a claim, so treating it like any claim is the rule, not an exception to code. Leaving the agents' input alone keeps their recordings valid.
- **Where:** `backend/app/skills/posting_match.py` (unchanged), `backend/tests/skills/test_posting_match.py`.

### M11.9 · Assessment Agent: drafting questions with human approval

#### T-348 · Questions carry a review status; only `approved` ones are ever drawn
- **What:** `assessment_questions` gets `status` (approved / pending / rejected, default approved), `origin` (bank / agent, default bank) and `reviewed_by`. The draw, "can this quiz start" and the next-step links (M11.10) count approved questions only. The bank loader manages `origin: bank` rows only, so it never deletes agent drafts.
- **Why:** the slice's rule: an agent-written question goes live only after a person approves it. Bank files are reviewed in git, so they load as approved.
- **Where:** `backend/app/db/models/assessments.py`, migration `2026_12_06-ec3d51497ba3`, `services/assessments.py`, `assessments/bank.py`.

#### T-349 · Drafts are reviewed with a command, and approved drafts live in the database, not the bank files
- **What:** `python -m app.assessments.review` drafts (`draft`), lists, shows, edits (from a JSON file in the bank's format; the draft stays pending), approves and rejects. A decided draft can't be decided again.
- **Why:** the slice allows "a command, for a start"; a review screen needs reviewer roles (M13). Writing approved drafts back into the JSON files would mix two id schemes.
- **Where:** `backend/app/assessments/review.py`, `backend/app/services/question_drafts.py`.
- **Watch out:** approved agent questions aren't in git. A database restore without them loses them, and `docker/start.sh` doesn't recreate them. Moving them into the bank files is a later choice.

#### T-350 · The Assessment Agent's guardrails: the bank's content rules, plus difficulty and near-duplicates
- **What:** the answer model applies `content_problems`, the same function the bank check uses. It requires both languages, 2-6 distinct options in the same number, a valid answer, a translated explanation, and no "all of the above"-style option; links are refused too. The LLM client sends a broken answer back once. `check_drafts` then drops a draft at another difficulty, or one at least 80 % similar (difflib) to an existing prompt or another draft, in English or French.
- **Why:** "exactly one correct option" can't be proved by code. The mechanical part (one answer index, distinct options, no multi-answer option) is checked, and the rest is the reviewer's job. One shared function keeps bank files and drafts to the same rules; the bank check now also refuses "all of the above".
- **Where:** `backend/app/agents/assessment.py`, `backend/app/assessments/bank.py` (`content_problems`, `MULTI_ANSWER`), `docs/design/prompts/assessment_agent.prompt.txt`.

#### T-351 · A new agent name, `assessment`, with no tools
- **What:** `assessment` is added to the agent names of the message envelope and to the tool permissions table, with no tools. It runs outside the three compared systems.
- **Why:** every agent needs a name in the envelope (D-007). The change only adds a name, and nothing that reads envelopes changes.
- **Where:** `backend/app/agents/runtime/messages.py`, `permissions.py`.

### D-041 · Removing the single-agent system (no slice)

#### T-352 · How System B was removed: code deleted, data deleted by a migration, tests moved to System C
- **What:**
  - **Deleted:** `agents/single.py`, `services/single_agent_workflow.py`, `docs/design/prompts/single_agent.prompt.txt`, the workflow `find_internships_single`, the evaluation system `single` (`SingleRanking`, the "C minus B" overhead row), three test files, and the five interface labels.
  - **Migration `2026_12_06-d914fefc746d`:** deletes the matches, runs, posting requirements and skills marked `single_agent`, then removes the value from the four CHECK lists.
  - **Tests that used System B as their example now use System C:** quota stop and resume, failure recovery, permissions. The quota test counts 4 jobs instead of 2, because System C also builds the profile.
- **Why:** D-041. Each removed test checked a System B feature. The tests of shared behaviour (quota, recovery, permissions) keep their meaning with the system that remains.
- **Where:** see D-041; `backend/eval/run.py`, `ranking.py`, `summary.py`, `tables.py`, `recovery.py`.
- **Watch out:** the past results in `backend/eval/results/` still contain System B runs; `eval.summary` ignores them now.

### M11.6 · Practical tasks

#### T-353 · Template files are hashed from our own copy, with LF and CRLF both accepted
- **What:** each task folder holds `template/`, exactly what the template repo holds. `template_hashes` computes each file's git blob hash twice, with LF and with CRLF line endings. A student's file matches if its hash is either one. The checker never asks GitHub for the template.
- **Why:** it solves the line-ending problem the M11.2 spike found (a Windows student's git can turn LF into CRLF) at no API cost, and saves the 3 requests that reading the template repo took. The recorded spike repos prove the local hashes equal GitHub's.
- **Where:** `backend/app/assessments/practical.py`, `backend/app/assessments/tasks/<id>/`.
- **Watch out:** a template repo must hold exactly the files in `template/`. Change both together. Ruff and mypy skip the task folders (`pyproject.toml`), so formatting can't silently change the bytes.

#### T-354 · Three tasks, one per skill, each proven solvable by a reference solution
- **What:** `python-slugify` (the spike's task, its template repo `skillgraph-team/spike-task-slugify`), `sql-top-customers` (one query, tested on SQLite by Python's `sqlite3`) and `rest-api-todo` (four FastAPI endpoints, tested with its test client). Each has 5 tests. A data test runs each task's tests with its `reference/` solution (all pass) and with the starting files (some fail).
- **Why:** the slice asks for Python, SQL and a REST API. SQLite and FastAPI's test client need no service in the workflow. One task per skill keeps the existing "one assessment per skill and format" rule.
- **Where:** `backend/app/assessments/tasks/`, `backend/tests/assessments/test_practical_data.py`.
- **Watch out:** the SQL and REST template repos (`skillgraph-team/task-sql-top-customers`, `task-rest-api-todo`) don't exist on GitHub yet. Students can't copy those two tasks until they're created from `template/`.

#### T-355 · The check's order, and what each failure means
- **What:** in order:
  1. **Repo:** it must exist and belong to the profile's GitHub account. Otherwise `repo_not_found` or `wrong_owner`.
  2. **Latest commit:** its tree may not be truncated (`tree_too_large`).
  3. **Files:** every non-student file matches the template (`files_changed`, with the files).
  4. **Python student files:** no import of the task's `forbidden_imports` and no call to `__import__`/`exec`/`eval` (`forbidden_code`, checked with Python's parser; code that doesn't parse is left to the tests).
  5. **Our workflow's run for that exact commit:** none yet is `waiting`; still running is `checking`; started after the deadline (GitHub's clock) is `submitted_late`; `success` is `passed`; anything else is `tests_failed`.
- **Why:** these are the M11.2 spike's rules, plus its two hand-offs (imports, the clock). Failures are results, not errors, so the student sees why and can try again.
- **Where:** `backend/app/assessments/submission_check.py`.
- **Watch out:** code in the same process as the tests could still tamper with them in ways the import check misses. The spike document lists this limit, and D-040 makes the result practice-level anyway.

#### T-356 · A practical attempt stays open until it passes or its 7 days end; checks are free within them
- **What:** `POST /assessments/attempts/{id}/check` with `{"repo"}` reads the repo and stores the repo, the last check and its time on the attempt (`details`, new column). A pass finishes the attempt and becomes `self_test` evidence ("Practical task 5/5", claim level, D-040). Anything else leaves it open. When the 7 days end, it's incomplete if never checked, else not passed. Limits: 2 attempts in 30 days; 24 hours of waiting after a window that didn't pass.
- **Why:** assessments.md §2-3 (resubmit freely within 7 days; the best result counts). The check reads GitHub with no cached answer (`cache_seconds=0`), because a run's status changes by the minute; unchanged answers still come back as free 304s.
- **Where:** `backend/app/services/practical_tasks.py`, `services/assessments.py`, `api/assessments.py`, migration `2026_12_06-95774e684ff7`.

### M11.7 · Practical task screens

#### T-357 · The practical task has its own page, linked from the quiz page
- **What:** `/skills/:skillId/task` shows:
  - the rules (tests, 7 days, attempts, the practice notice, the GitHub account needed);
  - the statement in the chosen language (`lang`, left to right);
  - the steps, with the link to the template repo;
  - the check, then the result.
  
  The quiz page now picks the skill's quiz explicitly (the list can hold both formats) and links to the task when there is one.
- **Why:** a task works differently from a quiz: days, not minutes; a repo, not answers. Two small pages are easier to read than one with two modes.
- **Where:** `frontend/src/pages/PracticalTaskPage.tsx`, `pages/SelfTestPage.tsx`, `App.tsx`.

#### T-358 · The page checks again by itself every 15 seconds while GitHub works
- **What:** after a check answers `waiting` or `checking`, `TaskCheck` sends the same check again after `polling.ms` (15 s), until the answer is passed or failed. "Check again" does it at once. Each check is one request to our backend, which reads GitHub with ETags.
- **Why:** the slice's goal (no frozen page while checking takes minutes). 15 s keeps the GitHub requests well inside the hourly limit of a token.
- **Where:** `frontend/src/components/TaskCheck.tsx`, `components/taskPolling.ts` (its own file so tests can shorten it without a lint warning).

### M13.6 · Search and filters API

#### T-359 · Posting search runs in Python over all postings, with the skill list's normalizer
- **What:** `GET /opportunities/search` reads every posting with its skill requirements and the caller's match categories, then filters in Python:
  - **Text:** every query word must start a word (accents and case ignored, M4.2) in the title, organization, location, text, or the en / fr / ar names of the skills the posting asks for.
  - **Skill:** the skill or any skill below it.
  - **Also:** location words, work mode, kind, posting language and the caller's category.
  
  Results come newest first, 20 per page by default (50 at most).
- **Why:** simple, and fast for the hundreds of postings M13 plans. The same normalizer as the skill finders gives the same accent and case handling. Skill names in three languages make an Arabic or French search term find English postings.
- **Where:** `backend/app/services/opportunity_search.py`, `backend/app/api/opportunities.py`.
- **Watch out:** at a few thousand postings, move the text part into PostgreSQL (`unaccent` plus full-text search) and the filters into SQL.

#### T-360 · Work mode is read from the location's words
- **What:** `work_mode` is `remote` when the location says "Remote" / « télétravail » / «عن بعد», `hybrid` when it says "hybrid" / « hybride », else `on_site`. There's no new column.
- **Why:** the curated postings write it in the location ("Lyon (hybrid)", "Remote"). A column can come with the importers (M13.4) if their sources give it.
- **Where:** `backend/app/services/opportunity_search.py` (`work_mode`).

### Issue #138 · Fallback when an Evidence Agent batch fails (follow-up to M6.6)

#### T-268 · A failed Evidence Agent batch falls back to the rules' judgement; the run is `partial`
- **What:** Plan 2's batches are now optional steps. A batch that still fails after its retries gets `judge` (System A's judgement, no explanation) for each of its skills' evidence, and the profile is saved. The run ends `partial` (saved as `succeeded` with `optional_steps_failed`, as before), and the run's result has a new list, `judged_by_rules`, shown on the run screen. If **every** batch fails, nothing was judged by the agent, so the run fails as before (first batch as the failed step) and the saved profile is untouched. A run that hits a limit is still `stopped` and saves nothing.
- **Why:** in the M6 checkpoint, 4 of 17 profiles were lost to one failed batch each (`eval/results/checkpoint-m6.md`). The other batches' agent judgements were good and were thrown away.
- **Where:** `run_profile_agents`, `_rules_judgements`, `_as_failed` in `backend/app/services/build_profile_workflow.py`; `ProfileChanges.judged_by_rules` in `backend/app/services/agent_profile.py`; `frontend/src/pages/RunPage.tsx`, `frontend/src/api/runs.ts`, locales `runs.changes.judged_by_rules`.
- **Watch out:** those skills keep `produced_by = "multi_agent"` (the run built the profile); only their links show it, through the rules' reason codes and no explanation. Marking them `rules` would change the skills screen's "Built by…" line, which reads the first skill's value. Not re-measured yet: re-run `eval.run --system agents` to see how many profiles it brings back.

### Repo setup script (no slice)

#### T-078 · `github_setup.py` creates only missing labels
- **What:** `ensure_labels` first lists the repo's labels (`gh label list --json name --limit 200`) and creates only the ones not there yet, like milestones and issues already do. Existing labels keep their current color and description.
- **Why:** `gh label create --force` on an existing label started returning HTTP 500 from GitHub, which stopped the whole setup before it reached the new M11–M16 milestones and issues. Skipping existing labels avoids that call entirely.
- **Also:** `--dry-run` now runs the read calls for real (they change nothing) and skips only the writes. Before, it skipped the reads too, so every dry run listed all labels, milestones and issues as "would create" and couldn't show what was actually new.
- **Where:** `scripts/github_setup.py` (`ensure_labels`, `GH.run`).
- **Watch out:** changing a label's color or description in the script no longer updates GitHub. Edit it on the website (Issues → Labels) instead.

### Session tooling (no slice)

#### T-042 · A hook tells Claude Code sessions about teammates' new work
- **What:** every time a prompt is sent, a `UserPromptSubmit` hook runs `scripts/session_check.py`. At most once every 30 minutes it fetches from GitHub and compares with the previous check. It looks for new commits on `origin/main` by someone other than you, new or updated open PRs, and new branches without a PR. If anything changed, a short note appears in the session; otherwise nothing happens. Its memory is `.git/claude-session-check.json`, one per clone and never committed. The first run only records a starting point.
- **Why:** CLAUDE.md's "Every session, before any work" check only runs when a session starts. A session left open overnight would otherwise never notice teammates' pushes.
- **Where:** `.claude/settings.json` (`hooks`), `scripts/session_check.py`.
- **Watch out:** it never blocks a prompt. If you're offline or `gh` is missing, it stays silent and tries again on the next prompt. Run `python scripts/session_check.py --force` to check by hand. To turn it off, remove the hook in `/hooks` or in `.claude/settings.json`. Commits are matched to you by git `user.name`.
