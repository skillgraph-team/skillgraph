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
| D-022 | Where opportunities come from beyond hand curation | Decided (Claude Code, autonomous mode; Rasen may overturn) | M13.1 |
| D-023 | Roles and organizations | Decided (contract; Claude Code, autonomous mode; Rasen may overturn) | M13.2 |
| D-024 | Email provider | Decided (Claude Code, autonomous mode; Rasen may overturn) | M13.9 |
| D-025 | What recruiters may see, and student consent | Decided (contract; Claude Code, autonomous mode; Rasen may overturn) | M14.1 |
| D-026 | Institution data: linking, aggregates, minimum group size | Decided (contract; Claude Code, autonomous mode; Rasen may overturn) | M15.1 |
| D-027 | Free and premium plans: weekly AI runs and documents for students, postings and contacts for employers | Decided (Rasen took the recommendation) | M16.1 |
| D-028 | How upgrades are paid for: activation codes now, Chargily Pay later | Decided (Rasen took the recommendation) | M16.2 |
| D-029 | MVP plus full product: M11–M16 are full milestones | Decided | — |
| D-030 | CVs and postings: English and French only; Arabic is interface-only (narrows D-012) | Decided | — |
| D-033 | Typed education and experience: education counts only through a certificate; experience counts like CV experience | Decided (contract) | M4.11, M12.2 |
| D-034 | LLM providers: Gemini first, Ollama as fallback (supersedes D-005's choice) | Decided | M2.2 |
| D-035 | Background runs: a thread pool inside the API process, not a separate worker | Decided | M5.7 |
| D-036 | The evaluation's correct answers (labels) are written by Claude Code | Decided | M1.6 |
| D-037 | How System B (one agent) does the same job as System C | Withdrawn by D-041 | M8.5 |
| D-038 | What the three-system evaluation compares: shared inputs, precision@k on labeled postings, no extraction for System B | Decided (Claude Code, autonomous mode; Rasen may overturn) | M9.1 |
| D-039 | How the interface is styled: plain CSS with design tokens, no UI library | Decided (Claude Code, autonomous mode; Rasen may overturn) | M10.7 |
| D-042 | Cohort figures over time: store protected snapshots or not | Open | M15.3 follow-up |
| D-043 | Certificates, portfolio websites and LinkedIn exports as evidence | Decided (contract) | M12.1–M12.9 |
| D-044 | Weekly re-sync: started by GitHub Actions; rebuilt by the system that last built the profile | Decided | M12.6 |
| D-045 | Certificate link check: supported issuers (Credly, Coursera, Udemy) | Decided (Claude Code, autonomous mode; Rasen may overturn) | M12.3 |
| D-046 | Profile history: one row per changed skill per rebuild, not snapshots | Decided | M12.7 |
| D-047 | The interface's look: the "Workspace" direction (sidebar, slate and indigo, Inter + IBM Plex Sans Arabic) | Decided (Rasen) | — |
| D-041 | No single-agent system: SkillGraph is a product, not a comparison (withdraws D-037) | Decided | — |
| D-048 | Check the CV against the code: read code files, who wrote them, team repos (extends D-006, D-009) | Decided (contract; Claude Code, Rasen asked for the rework) | M18.1 |
| D-049 | The rules decide facts, the Evidence Agent reads language and doubtful code (changes D-048 point 1) | Decided (Claude Code, at Rasen's request; Rasen may overturn) | M18.8 |
| D-050 | A skill only the CV supports is shown to the student as "Described on your CV", not "Demonstrated" (display only) | Decided (Rasen) | — |
| D-051 | What the student types counts like the CV ("Described by you"), and recruiters see it too, with a consent that says so (extends D-050, D-025) | Decided (Rasen) | M18.11 |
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
  5. **`context` and `result` are plain JSON; errors are a code + developer note + `retryable` flag.** *Why:* agents only see what they're given (no database objects), the log stores the envelope as is, and users never see raw error text. *Update 2026-12-22 (T-454, asked for by Rasen):* the log keeps a task's `context` on its first copy only, since every copy has the same one; the envelope itself is unchanged.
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
- **Status:** Decided by Claude Code on 2026-12-12 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it.
- **Constraint:** only sources whose terms allow it (no scraping against terms, SPEC non-goal). Candidates: public job APIs, RSS feeds, partner employers, university career offices, direct employer submissions (M13.3).
- **Options considered:**
  1. **Chosen (A): Arbeitnow and Remotive APIs now; Algerian postings through employers (M13.3) and university career offices.** *For:* $0, no keys or approval, terms ask for credit and links (kept anyway), enough volume for importers and notifications. *Against:* few Algerian postings at first; some terms only known from third-party summaries; Remotive allows few fetches a day.
  2. *(B) Adzuna and Jooble.* *For:* wider coverage (France; Jooble maybe Algeria). *Against:* keys to register or request; Adzuna's free key is for evaluation, commercial use needs a written agreement; Algeria unconfirmed.
  3. *(C) Only direct submissions and partners.* *For:* no third-party terms. *Against:* too few postings.
- **Before M13.4 ships:** read Arbeitnow's and Remotive's own terms; request a Jooble key and check Algeria; ask Emploitic (no public API) about a partner feed.
- **Amended in M13.4 (2026-12-12), after reading the official terms:** **Arbeitnow only.** Remotive's terms call "displaying our jobs in order to collect signups/email addresses" a breach, and SkillGraph shows postings only to signed-in users; Remotive comes back only if postings become public or Remotive agrees in writing. Arbeitnow states no limits or attribution rule, but asks commercial users to arrange a fee: to settle before a commercial launch.
- **Where:** `docs/research/opportunity-sources.md`.

### D-023 · Roles and organizations (contract)
- **Status:** Decided by Claude Code on 2026-12-11 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it. Replaces M7.1's "no admin role in the MVP".
- **Question:** the roles (student, organization member, organization admin, platform admin), what each may do, and how an organization is created and verified. Used by M13–M16.
- **Options considered:**
  1. **Chosen (A): every account is a person; organization roles come from memberships, and platform admin is a flag.** An `organizations` table (employer, university or training center) and `memberships` (user, organization, `admin` or `member`). One person can be a student and also an employer's member, or belong to several organizations. *For:* matches reality (a teacher can also have a profile; a recruiter can work for two firms); one permission check for every endpoint. *Against:* two tables and a check per request.
  2. *(B) One role per account* (student / employer / university / admin) in a column. *For:* simplest. *Against:* one person can't be two things, an account belongs to one organization at most, and changing a role changes what the account is.
- **Verification:** an organization is created by any signed-in user, who becomes its admin. It starts **unverified**; a **platform admin** verifies it by hand. Automatic checks (email domain) need email (D-024, Open). Features that touch students' data (candidate search, institution analytics, M14–M15, M11.12) will require a **verified** organization.
- **What each may do:**
  - **Any signed-in user (a student):** their own data, as before; create an organization; see the organizations they belong to.
  - **Organization member:** see their organization and its members; act for it in later features once it's verified.
  - **Organization admin:** the member's rights, plus rename the organization, add existing accounts as members, change roles, remove members. An organization always keeps at least one admin. Admins can't verify their own organization.
  - **Platform admin:** list every organization, verify and un-verify them, read the audit log. Granted only by a command on the server (`python -m app.auth.admins grant <email>`), never through the API.
- **Audit log:** sensitive actions are recorded: organization created, verified or un-verified; member added, removed or role changed. M14 adds profile views by organizations. Entries keep the action, its time, the organization and the accounts involved. Deleting an account blanks its id in the entries (they stay, without the person).
- **Where:** `docs/design/roles.md`.

### D-024 · Email provider
- **Status:** Decided by Claude Code on 2026-12-12 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it.
- **Question:** a free email provider (sending limits, deliverability, sign-up requirements) or no email. Used for password reset and notification digests.
- **Options considered:**
  1. **Chosen (A): plain SMTP, configured by environment variables, any provider.** Python's `smtplib` (no new dependency); development and tests write emails to a folder instead. *For:* no lock-in (switching provider is configuration, like the model-agnostic LLM rule); several providers offer a free SMTP tier. *Against:* deliverability depends on the provider and on the sending domain's setup (SPF/DKIM), chosen at launch.
  2. *(B) A provider's HTTP API (e.g. Resend).* *For:* simple sending, good deliverability. *Against:* a new dependency, a verified domain, one vendor.
  3. *(C) No email.* *Against:* no password reset, no digests (M13.10).
- **Rules:** unverified addresses get only verification and reset emails; links are one-time, stored as hashes; reset links expire after 30 minutes, at most 3 an hour.
- **Where:** `backend/app/email/`, `backend/app/services/account_emails.py`; settings `EMAIL_MODE`, `EMAIL_OUTBOX`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `APP_URL`.

### D-025 · What recruiters may see (contract)
- **Status:** Decided by Claude Code on 2026-12-11; Rasen chose the recommended option in autonomous mode and may overturn it.
- **Question:** visibility levels, what is never shared (CV file, contact details before acceptance), how long profile views are logged, and what Algeria's personal data law (Law 18-07) requires.
- **Options considered:**
  1. **Chosen (A): three opt-in levels.** `hidden` (default), `skills` (pseudonymous card: skills, status, confidence, field of study, city), `skills_with_evidence` (adds evidence summaries: kind, date, reason code; never quotes or links). *For:* students share skills without what backs them if they wish; easy to defend under Law 18-07 (explicit consent, stated purpose, time limits). *Against:* three levels to build and test in M14.2–M14.3.
  2. *(B) Two levels* (hidden / visible with evidence summaries). *For:* simpler. *Against:* no way to share skills without their evidence.
- **Rules:** only verified employers see anything. The CV, name, contact details and links are never shared until the student accepts that organization's contact request (name and email; links only if ticked). Each organization gets its own candidate code. Views are audit-logged, shown to the student (organization, date) and kept 12 months. Contact requests expire after 30 days; declining looks like no answer. Turning sharing off hides the student at once and cancels pending requests; organizations keep no copies, only anonymous audit entries. Account deletion as today.
- **Law 18-07 / 25-11:** our reading and the points that need professional advice before a real launch (ANPDP declaration, hosting abroad, DPO, breach notification) are in the design page.
- **Where:** `docs/design/sharing.md`; wording in `frontend/src/locales/*.json` under `sharing.*`.

### D-026 · Institution data (contract)
- **Status:** Decided by Claude Code on 2026-12-11 under Rasen's autonomous-mode instruction (take the recommended option, record it, report it). Rasen may overturn it.
- **Question:** how students link to an institution (code + consent), what aggregates institutions see, and the minimum group size below which no figure is shown.
- **Options considered:**
  1. **Chosen (A): aggregates only, minimum group of 10, individual data only with a separate consent.** Students link with a code per programme and year plus explicit consent, and unlink at once. Every figure and every table cell covers at least 10 students; a second cell is hidden so none can be worked out by subtraction; groups are fixed (institution, programme and year). *For:* nobody can be singled out, even in small programmes; simple to explain and test. *Against:* small programmes see little until more students link.
  2. *(B) Minimum group of 5, and institutions see their linked students individually unless they opt out.* *For:* more useful figures sooner. *Against:* 5 is easy to re-identify in a class; opt-out isn't the explicit consent D-025 and Law 18-07 call for.
- **Where:** `docs/design/institutions.md`; wording under `institution.*` in the locale files.

### D-027 · Free and premium plans
- **Status:** Decided (Rasen, 2026-12-13, took the recommendation). M16.1.
- **Question:** what the free and premium plans include, for students and for organizations; limits also protect the free LLM allowance.
- **Options:** *(A) limit only what costs us* (AI agent runs, stored documents; employers' postings and contact requests), everything else free. *(B) premium-only features* (e.g. the report, assessments or candidate comparison only on premium). A protects the LLM allowance and keeps the core promise (evidence-based profile, matching) free for students; B is a stronger upsell but hides the product's main value from the pilot students.
- **Choice:** A. Students: AI runs per week 3 free / 30 premium, uploaded documents (CVs, LinkedIn exports, certificates) 5 / 50. Employers: active postings (pending or approved) 2 / 25, contact requests per week 10 / 100. Universities: no limits during pilots. Weeks start Monday 00:00 UTC. The rules, matching, report and self-tests are never limited.
- **Consequences:** `users.plan`, `organizations.plan`; `app/services/plans.py` holds the numbers; over a limit → 403 `plan_limit_reached` with the limit and reset time. How to pay: D-028 (M16.2).

### D-028 · How upgrades are paid for
- **Status:** Decided (Rasen, 2026-12-13, took the recommendation). M16.2; research in `docs/research/payments.md`.
- **Question:** which payment options actually work for a team in Algeria with no company yet; fallbacks are a provider's test mode for the demo or activation codes during pilots.
- **Options:** *(1) activation codes now, Chargily Pay later*; *(2) Chargily Pay (EDAHABIA, CIB) in test mode now*; *(3) a merchant of record (Lemon Squeezy, Polar)*. 2 shows a card payment in the demo but can't go live without a business; 3 pays out to Algeria but students rarely have international cards.
- **Choice:** 1. A platform admin creates activation codes (plan, number of days, number of uses); a student or an organization admin redeems one and is premium until it ends. Payment happens outside the app during pilots (a transfer, or a partner paying for a batch). Once there is a registered business, a Chargily checkout and webhook grant premium the same way.
- **Consequences:** M16.3 builds codes and their redemption (no provider); a plan gets an end date (`plan_expires_at`).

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
- **Made precise by Rasen on 2026-12-23:** version 1 is for computer science and AI students and graduates. **Reading code against the CV (D-048) is version 1's way of checking a CV, not the product's limit:** the lasting idea is to check a CV against the person's own work, whatever form that work takes in their field. What counts as work in mathematics or biology is decided in M17, before anything is built for them.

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
- **Choice:** the app calls **Google's Gemini API** (free tier, `gemini-3.5-flash-lite` today; `gemini-3.8-flash` until 2026-12-21, often overloaded) first. When Gemini fails (daily quota used up, rate limit, "high demand", timeout), the same request goes to **a local model through Ollama** (`qwen2.5:7b` today). Provider order and models come from config, so either can be swapped without code changes.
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

### D-047 · The interface's look: the "Workspace" direction
- **Status:** Decided (Rasen, 2026-12-14). Keeps D-039 (plain CSS and tokens); changes what the tokens and shared classes say.
- **Options:** three original directions drawn as dashboards: *(A) Ledger*, calm and editorial (warm paper, serif headings, ruled lists); *(B) Workspace*, a modern app (dark sidebar menu with icons, white content, one indigo accent, figure tiles); *(C) Campus*, friendly and bright (pill menu, rounded cards, violet and yellow).
- **Choice:** B. Reads most like a platform, the sidebar has room for the 9–10 menu entries, and colour is kept for meaning (statuses, match categories).
- **Consequences:** `tokens.css` holds the slate/indigo palette (every pair still WCAG AA, `contrast.test.ts`); fonts Inter and IBM Plex Sans Arabic (@fontsource, replacing Noto); `components/AppFrame.tsx` shows the menu as a sidebar while logged in on wide screens, a bar above the page on narrow ones; `NavIcon.tsx` draws the menu icons. Mock-ups: the "SkillGraph design directions" canvas.

### D-046 · Profile history: one row per change, not snapshots
- **Status:** Decided (Rasen, 2026-12-13, took the recommendation). Raised by M12.7.
- **Question:** how to store what each profile rebuild changed.
- **Options:** *(A) one row per changed skill per rebuild* (before/after status and confidence, cause, a copy of the evidence codes): simple newest-first paging, each change stored once; more rows. *(B) a snapshot of the whole skill list per rebuild*, changes worked out when read: can show any past profile; slower reads, paging by change is awkward, the cause still needs storing.
- **Choice:** A. Table `profile_changes`, deleted with the user.
- **Consequences:** `schema.md`; `app/services/profile_history.py` is called by every path that rewrites skills.

### D-045 · Certificate link check: which issuers are supported
- **Status:** Decided (Claude Code, autonomous mode, 2026-12-13; Rasen may overturn). Raised by M12.3; applies D-043.
- **Question:** which issuers' credential pages the backend may open to check a certificate (no free-form addresses: SSRF).
- **Choice:** **Credly** (`credly.com/badges/…`), **Coursera** (`coursera.org/verify/…`, `/share/…`, `/account/accomplishments/{verify,certificate,specialization}/…`) and **Udemy** (`udemy.com/certificate/UC-…`), `https` only (chosen over a longer list including LinkedIn Learning and Microsoft Learn, whose pages need a login or are built by scripts, so a check would rarely work).
- **Terms:** all three publish these pages so a holder can share them for verification; we read one page per check, only when the user asks, identify ourselves (`SkillGraphBot`) and obey robots.txt. No bulk crawling, nothing stored but the outcome. Review again before a public launch.
- **Consequences:** `app/ingestion/credential_pages.py` (`ISSUERS`); adding an issuer is one entry plus a recorded page in `tests/fixtures/credentials/`. A certificate with only a credential id (no link) stays `unchecked`.

### D-044 · Weekly re-sync: what starts it, and who rebuilds
- **Status:** Decided (Rasen, 2026-12-13). Raised by M12.6.
- **Question:** the free Render service (D-008) sleeps after 15 minutes and has no free cron jobs. What starts the weekly re-import, and which system rebuilds the profile?
- **Choice:**
  1. **A scheduled GitHub Actions workflow** (`.github/workflows/resync.yml`, weekly plus a manual button) runs `python -m app.jobs.resync` against the database directly, with `DATABASE_URL` and the API keys as repository secrets. Chosen over a scheduler inside the backend, which never runs while the free service sleeps.
  2. **The profile is rebuilt by the system that last built it:** rules-built profiles by the rules; agent-built ones by a paced agent run, at most `--max-agent-runs` a week. Over the cap they wait for next week and are never downgraded to the rules. Chosen over "rules only", which would replace the agents' judgements every week.
- **Consequences:** a per-user switch (`profiles.resync_enabled`, on by default); nothing runs for users without GitHub or portfolio consent. The notifications jobs (M13.10) can reuse the same workflow pattern.
- **Update (2026-12-22, T-448):** an agent-built profile gets its weekly agent run only if a source changed since the agents' last build.

### D-043 · Certificates, portfolio websites and LinkedIn exports as evidence (contract)
- **Status:** Decided (Rasen, 2026-12-13). Extends the evidence model (D-006, D-033). **Contract owner: Rasen.** Raised by M12.1.
- **Question:** how M12's new sources fit the evidence model: what a checked certificate link changes, and how a portfolio website's projects count.
- **Choice:**
  1. **A checked certificate link raises confidence only** (chosen over "a known exam-based certification counts as `assessed`"). A certificate stays a claim type. Its link is `checked` (the issuer's page exists and matches the name and title), `mismatch` (it exists but doesn't match: the link is `weak`, `certificate_link_mismatch`), `unchecked` or `none`. A supporting certificate with a checked link (`certificate_link_checked`) counts as two independent links, the certificate and the issuer's record, so on its own it gives **claimed · high**.
  2. **A portfolio project is a new work type, `portfolio_project`** (chosen over reusing `cv_project`), judged by the same test as `cv_project`, from a source of kind `portfolio`.
  3. **A LinkedIn PDF export is a source of kind `linkedin_pdf` that reuses the CV types** (its Skills, About, Experience, Projects and Education sections; its "Licenses & certifications" entries are `certificate` evidence).
- **Why:** finishing a course isn't doing the work, and we can't tell a course certificate from a proctored exam reliably; a curated "exam" list would need upkeep and a wrong entry would over-promise to employers. A separate portfolio type lets screens and reports say where a project came from.
- **Consequences:** `docs/design/evidence-model.md` §2–§5 and §9, `schema.md`, `app/db/values.py` and a CHECK-list migration (M12.1). M12.3 stores the link status on the certificate source; M12.4/M12.5 write the new kinds; M12.9 sends checked or mismatched certificates to the rules only (the check is a fact, not a reading).

### D-042 · Cohort figures over time: store protected snapshots or not
- **Status:** Open. Raised by M15.3 (Claude Code, 2026-12-12); M15.3 shipped without it.
- **Question:** M15.3's goal includes "changes over time", but D-026 says figures are computed when asked, never stored, so that unlinking takes a student out at once. Showing a trend needs past figures.
- **Options:**
  1. *(A) Monthly snapshots of already-protected figures* (every count ≥ 10, the same suppression as now), kept 24 months. *For:* real trends; the stored numbers are about groups, never a person. *Against:* a student who unlinks stays inside past months' numbers; D-026 needs a sentence saying so, and the consent text must say it.
  2. *(B) No stored history: compare "now" with "when each student linked"* using the dates already in the database. *For:* nothing new stored, unlinking stays instant everywhere. *Against:* not a real trend (profiles are rebuilt, statuses change without dates), weaker for the presentation.
- **Recommendation:** A, with the consent text updated in all three languages.

### D-052 · "Your next commit": one small change to a repository the student has
- **Status:** Decided by Claude Code on 2026-12-31, after Rasen asked for the idea; Rasen may overturn it. Statuses, scores and matching don't change; no migration.
- **Choice:** fixed rules pick one change from a short list and one repository it fits, and count the open strong and partial matches where it closes a gap. Worked out when read, stored nowhere.
- **Weak matches don't count:** with them, a simulated machine-learning student was told that a CI workflow helps with DevOps internships they don't fit. The cost: 10 of the 18 simulated students get no suggestion.
- **Rejected for now:** *the Development Agent writes the suggestion from the start*: more specific, but it costs a model call, can invent files, and nothing guarantees SkillGraph would recognise the result. Proposed as M19.3, on top of the rules.
- **Where:** [next-commit.md](design/next-commit.md), `backend/app/skills/next_commit.py`, `GET /next-commit`.

### D-053 · Likeliest roles: a list written by hand, compared with the matching rules
- **Status:** Decided (Rasen, 2026-12-31: "the skills are right"). Built by Claude Code after Rasen asked for the section. Statuses, scores and matching don't change; no migration.
- **Proposal:** 19 entry-level roles with their skills in two CSV files, scored by `match_posting` exactly like an internship. A role whose core skill the profile lacks isn't listed. Worked out when read, stored nowhere. Categories in words, no percentage (match-explanations.md).
- **Other option:** *work out the roles from the postings*: follows the market, but the 33 curated postings are too few (one or two per role), and the skills would change with every import.
- **Limits:** the skill lists are a judgement, not data from employers; a role says nothing about the level or the studies asked for.
- **Where:** `backend/app/skills/data/roles.csv`, `role_skills.csv`, `backend/app/skills/roles.py`, `GET /roles`.

### D-054 · A wider skill list, still written by hand
- **Status:** Rasen asked for many more computer science skills on 2026-12-31. The source and the size were chosen by Claude Code; Rasen may overturn them. Replaces the limit of 300 skills (M4.1). Statuses, scores and ids don't change; no migration.
- **Changed the same day (Rasen: "make sure that the skills are something companies actually look for"):** each added skill must be asked for in job ads (M22.2). Counted in 2,367 tech ads (Hacker News "Who is hiring" 2026, Arbeitnow, Remotive): it stays with at least 3 different mentions, or if it's on O*NET's in-demand list. 227 stayed, 107 were retired (school topics such as dynamic programming, tools such as Nmap or Drupal), so the list has **472**. The counts are in `demand.csv` and `retired_skills.csv`. *Limit:* start-ups and Germany weigh a lot in these ads, French and North African employers little.
- **First choice:** 579 skills instead of 245, written by hand, with a limit of 700 (now 600). The names of in-demand tools were checked against O*NET's list of 180 "hot technologies" (US Department of Labor, CC BY 4.0). Office, medical and accounting products on it were left out.
- **Rejected:** *importing ESCO* (EU, free with a credit): general skills with few tools, its download asks for an email address, and thousands of entries would each need checked names and learning links. *Lightcast Open Skills*: its pages disagree on commercial use. *Computer Science Ontology* (CC BY 4.0): research topics, not job skills.
- **Why by hand:** a name is only useful if it can't mean something else. "SAS" is also a French company form, "Chef" a job title, "Julia" a first name.
- **Cost:** the agents that read CVs and postings are sent the whole list: about 5,500 tokens per call instead of 2,500 (6,700 with 579 skills) (estimated from the text's length). The local model then needs its 16k window instead of 8k, chosen automatically, so it runs slower. Live agents were not rerun.
- **Limits:** the French and Arabic names need a fluent reader. The hand labels predate the new skills, so the evaluation counts a correct new skill as wrong.
- **Measured with the rules at 579 skills, before and after:** skills on the 17 test CVs: recall 95 % both times, precision 95 % to 82 %; the extra finds were read and are in the CVs. Matching: no unsuitable pair called strong; suitable pairs called strong 39 % to 35 % (one pair, whose posting now lists more nice-to-have skills); unsuitable pairs called partial 7 to 5. At 472 skills: precision 86 %, recall 95 %; suitable pairs called strong 39 %, as before the change; unsuitable ones called partial 6. The saved files in `backend/eval/results/` are older than several rule changes and were left as they are.
- **Where:** `backend/app/skills/data/`, rules for new names in its `README.md`, `backend/tests/skills/test_wide_skill_list.py`.

### D-051 · The student's own words count alike, and recruiters see it
- **Status:** Decided (Rasen, 2026-12-23). Extends D-050 and the sharing contract (D-025). Statuses, scores, ranking and `code_check` don't change; no migration.
- **Decision:** a skill or a match that rests only on the CV or on what the student typed in the app (a project, an experience, a skill added by hand) reads "Described by you", and a recruiter reads "Described by the candidate", because nobody but the student says it.
- **Extended (Rasen, 2026-12-23, M18.12):** the text of the student's own website counts the same way, because the student writes it too. A repository linked from the site still counts as code when it's imported.
- **Consent:** the sharing text now says it at both levels. Whoever agreed before `SHARING_TEXT_DATE` keeps sharing exactly what they agreed to; the new fact is null for recruiters until the student agrees again on the Privacy page.
- **Rejected:** *sending the fact for old consents without asking*: it says what a status rests on, which the old text didn't promise. *Pausing their sharing until they agree*: they would vanish from searches over a detail, though their consent still covers the rest.
- **The comparison:** the Matching Agent is told which demonstrated skills only the candidate describes. A text that calls one shown without saying so is dropped for the rules' summary.
- **Limits to state openly:** the status filter still finds these skills under "demonstrated" (a hint says so). An uploaded certificate or a passed self-test still brings "Demonstrated" back next to a CV sentence.
- **Where:** [evidence-model.md](design/evidence-model.md) section 11, [sharing.md](design/sharing.md) sections 2 and 8, `is_self_described` in `backend/app/skills/code_check.py`, `shown_skills` in `backend/app/services/candidates.py`, `agreed_to_present_text` in `backend/app/services/sharing.py`.

### D-050 · A skill only the CV supports reads "Described on your CV"
- **Status:** Decided (Rasen, 2026-12-23). Adds to D-048; the statuses (D-006) don't change.
- **Why it came up:** with the simulated students, 69 of 72 false claims written as real work on a CV got `demonstrated` ([evaluation.md](evaluation.md) section 6c). The rules read the sentence correctly; nothing checks that it is true.
- **Decision:** when nothing but the CV supports a `demonstrated` skill, the student's screens say "Described on your CV". Reason: the label then says what was really checked. Statuses, confidence, stored data, matching, scores and what the agents are told stay as they are.
- **Rejected:** *a CV sentence gives at most `claimed`*: students whose real work is private would lose the status, and every hand label and measured score would have to be redone.
- **Not covered here:** what recruiters see, and what the student types in the app: decided in D-051. University screens show the status. A passed self-test still restores "Demonstrated".
- **Where:** [evidence-model.md](design/evidence-model.md) section 11, `supported_by_cv_only` in `backend/app/skills/code_check.py`, `frontend/src/skills/shownStatus.ts`.

### D-049 · The rules decide facts, the Evidence Agent reads language
- **Status:** Decided by Claude Code on 2026-12-23 at Rasen's request; Rasen may overturn it. Changes point 1 of D-048. The architecture, the five agents, the evidence types and the statuses don't change.
- **Why it came up:** the Evidence Agent was asked about every piece, including those whose answer is already fixed (an education line is always weak, a language share is a number, a fork can't support). On code it scored the same as the rules; on CV sentences it is clearly better ([evaluation.md](evaluation.md) sections 2 and 6b).
- **Choice:** each evidence type says who decides it, in one table (`DECIDED_BY_RULES`, `backend/app/skills/who_decides.py`):
  1. **The rules:** `cv_education`, `repo_dependency`, `repo_readme`, `repo_language`, `user_added`, `self_test`, `assessment`, and a `certificate` whose link was checked.
  2. **The agent:** CV lists, summaries, experience and projects, typed projects, portfolios, and the other certificates.
  3. **`repo_code`, by its facts.** The rules decide code that fails a fact (section 3.2b of the evidence model, an unused import, almost no code, an untouched starter file) and code that is **clear**: used at least twice, in a file with at least 10 lines of code (a configuration file has no such count), that isn't a starter file. The rest is **doubtful** and goes to the agent.
  4. A skill's status is computed over all its pieces, whoever judged them. A run that needs no agent succeeds, and its profile says "Built by the fixed rules".
- **Rejected:** *The agent keeps judging everything*: calls and time spent on answers the rules or the guardrails overrule. *The rules decide all code*: a single use or a changed starter file needs reading. *Widening `rules_only`*: matching uses it to leave evidence out, so facts would disappear from the matches.
- **Measured** (same day, before and after; evaluation.md section 6b): on code, 14 calls instead of 37 with the same scores; on 17 CV profiles, 58 and 64 calls instead of 65, with no accuracy lost.
- **Limit to state openly:** nobody reads clear code any more, so code copied from a tutorial counts if the person's commits are in the file. The facts can't show it.
- **Another field** adds its evidence types, one line each in the table (rules, agent, or a test on the location), and its rules in `judge`. The build, the agents and the statuses stay. A test fails if a type has no line.

### D-048 · Check the CV against the code (contract, extends D-006 and D-009)
- **Status:** Decided by Claude Code on 2026-12-23, after Rasen asked for the rework ("rework the project how you see fit"). Rasen may overturn it. The main idea (a CV and GitHub repos in, skills out) and the architecture don't change.
- **Why it came up:** `repo_code` was in the evidence model but nothing produced it (T-149), so a repo could only show a language, never a framework. 94 of the 115 "demonstrated" test labels rest only on CV sentences, and a made-up CV with one sentence naming a posting's skills was a `strong` match for all 33 postings. Team repos counted for nobody.
- **Choice:**
  1. The import reads up to 12 code files a repo and the rules find skills **used** in them (`repo_code`). The rules decide the clear ones, and the Evidence Agent judges the doubtful ones (D-049; at first it judged each one).
  2. **Who wrote it counts.** In a repo with several contributors, code supports a skill only if the person has commits in that file. A **team repo** the person adds by name can therefore give `repo_code` evidence; its language shares still can't.
  3. AI tools credited in commit messages are **shown as information**; they never change a status.
  4. Each skill says how the CV and the code compare (`code_check`), and a match says when it rests on the CV only. Neither changes a status, a score or a label.
- **Rejected:** *CV sentences no longer give `demonstrated`*: more honest, but it rewrites the hand labels and every measured number, and punishes students whose code is private; showing the basis tells the reader the same thing. *GitHub login (OAuth)*: proves the account, but needs a secret and private-data handling (D-009 stands).
- **Limit to state openly:** code shows that a project uses a skill, not that the student understands it.
- **Scope:** version 1, computer science and AI (D-032). Another field adds its own evidence types and rules beside `repo_code`; the statuses, the agents and the comparison with the CV stay.
- **No migration:** repo data lives in `sources.details`, and the types already exist.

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

T-entries: docs/techlog/. Find one with grep -rn 'T-033' docs/techlog
