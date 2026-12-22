# Demo script (M10.3)

About **10 minutes**, three personas, with a fallback for every step that can fail live.
The CVs are in `docs/demo/cvs/` (made-up evaluation test profiles; regenerate with
`cd backend && uv run python ../scripts/demo_cvs.py`).

## The one idea to get across

SkillGraph is an **orchestrated multi-agent system**: several AI agents, each with one job,
run by a plan in our own code (no agent framework). The demo shows it on real run pages:

```mermaid
flowchart LR
    CV[CV, GitHub, projects] --> R1[Fixed rules<br>find skills]
    CV --> P[Profile Agent<br>finds skills the rules miss]
    R1 --> E[Evidence Agent<br>judges each quote]
    P --> E
    E --> PR[(Skill profile<br>status computed by rules)]
    PR --> O[Opportunity Agent<br>reads the best postings]
    O --> M[Matching Agent<br>explains the match]
    M --> D[Development Agent<br>suggests next steps]
    D --> RP[Report]
```

Three things to say about it, each visible on screen:
1. **Each agent has one job and passes its result on.** The run page's agent column shows the hand-offs.
2. **Agents propose, code decides.** An agent never writes to the database and can't call anything. Its quotes must be in the source, and fixed rules compute the status from its judgements.
3. **When an agent fails, the app keeps working.** Failed steps are retried, then the rules take over that part where they can; if the run fails, the old profile stays.

## The personas

| | CV | Who | What the demo shows | Expected result (rehearsed 2026-12-04, rules) |
|---|---|---|---|---|
| **A** | `persona-a-devops-en.docx` (English) | Final-year cloud and network student, AWS certificate, Terraform repo | The happy path: skills with their evidence, strong matches | 15 skills (6 demonstrated); **3 strong matches**: Cloud Engineer Intern (AWS), DevOps Intern, Stage – Ingénieur DevOps |
| **B** | `persona-b-web-php-fr.docx` (French) | Licence pro web, PHP/Laravel in an internship | French CV, then the **Arabic** interface: screens switch, quotes stay in French | 13 skills; **1 strong** (Développeur web Laravel), 2 partial (PHP/Symfony, software internship) |
| **C** | `persona-c-mobile-en.docx` (English) | Third-year student, Flutter repo, Kotlin only from a course | Few matches: **gaps and next steps** are the story | 10 skills; **1 partial** (Mobile Developer Intern, Flutter), the rest weak |

The numbers come from the rules (System A). The AI agents (System C) give similar
matches; their measured quality is in `backend/eval/results/` (M9.2).

## The day before

1. On the demo site (https://skillgraph-qzec.onrender.com, or the laptop backup), create
   the three accounts (`demo-a@…`, `demo-b@…`, `demo-c@…`, a password you'll remember).
   **Set account B's language to French before its AI runs**: the agents write in the
   account's language. For each: upload its CV, click **Build my profile**, then **Rebuild with the AI agents**,
   and on **Report**, **Find internships**. Wait for both runs to finish.
   These finished accounts are the **recorded runs**: if anything fails live, log into
   them and show the result (and the run page's step-by-step timeline). Accounts prepared
   before 2026-12-22 show the old, longer runs: run both again.
2. On account A, open both run pages and keep their addresses: **Skills → See how the agents
   worked** (Profile, Evidence) and the link on **Report** (Opportunity, Matching,
   Development). They are the architecture part of the demo.
3. Record a screen video of the whole path once (Windows: **Win+Alt+R** starts and stops
   the Xbox Game Bar recorder) as the last fallback.
4. Don't run evaluations with the demo's Gemini key that day (D-008: 500 requests a day).
5. Have the laptop backup ready: `docker compose up --build app` → http://localhost:8000.
6. For the plan beat (M16.3): as a platform admin, create one student activation code
   (`/api/docs` → `POST /api/admin/activation-codes`, `{"audience": "student", "days": 30,
   "max_uses": 5}`) and write it down. On account C, start AI analyses until **Plan**
   shows "3 of 3 · limit reached" (or show the limit message on the 4th).

## On the day

- Open the site **5 minutes early** (the free service sleeps; the first visit takes a minute).
- Check `/api/health` says `"status":"ok"`.
- Log out of everything; open a private window for the live part.

## The path

| Time | Do | Say | If it fails |
|---|---|---|---|
| 0:00 | Open the site; show the **Log in** page; switch the language menu to Français and back | "Three languages, Arabic right-to-left." | — |
| 0:30 | **Sign up** as a new user (persona A) | "Only an email and password; the privacy notice says what's stored." | Log into prepared account A. |
| 1:00 | **Sources** → upload `persona-a-devops-en.docx` | "SkillGraph reads the CV in its language." | Use account A (CV already there). |
| 1:30 | **Skills** → **Build my profile** (rules, instant). Open a skill under **Demonstrated**: show the quote and the status | "Every skill points to its evidence: *demonstrated* when there's work behind it, *claimed* when it's only listed." | — |
| 2:30 | **Rebuild with the AI agents**; the run page opens and fills in as it works | "The orchestrator gives the CV to the Profile Agent, then sends the evidence it found to the Evidence Agent, several skills at a time. Every hand-off is a logged message, with its time and tokens." | Open account A's finished run page (the recorded run). |
| 3:30 | **Opportunities** → **Match me with the postings** (a new account has no matches until then; under a second) → the three strong matches; open one | "Each match says which required skills are shown, which are only claimed, and what's missing." | Account A. |
| 4:00 | Log into prepared account **A**: the **Find internships** run page, then its **Report** | "Three other agents: one reads the postings, one explains the match, one suggests next steps. Each gets only what it needs and can't call anything, so an order hidden in a CV has nothing to act on. Python code checks every answer before it's saved." | Show the diagram above. |
| 5:00 | Account A: **Skills → graph** | "The same evidence as a graph." | Skip: go on to B. |
| 5:30 | Log into prepared account **B**; switch to **العربية** | "The whole interface is right-to-left, but quotes from the French CV stay in French." Don't press **Match me with the postings** here: in a new language it replaces the agents' explanations with the rules'. | Laptop backup. |
| 6:30 | Log into prepared account **C**; **Report** | "Only one partial match: the report says which gaps matter most and gives concrete next steps." | Screenshot / video. |
| 7:30 | Account C: **Plan** → type the activation code → **Upgrade** | "Free plan: 3 AI analyses a week. Premium comes from a code during pilots; the limits rise at once. Card payment (Chargily) comes with a registered company." | Skip: the business-model slide says it. |
| 8:30 | Back to slides: the evaluation results (M9.4) | "We measured how well the multi-agent system does, with the fixed rules as a reference." | — |

**Timing.** In the dry run of 2026-12-14 (local app, no talking) every rules step answered within 5 s, so the times above are speaking time. Since 2026-12-22 the Evidence Agent judges skills in batches: a profile takes about 4 AI calls instead of 19, and took **22 s on average** in the evaluation (it used to take minutes). The new version hasn't been rehearsed on the demo site yet. Gemini can still be slow or return errors (on 2026-12-14 a run was stopped after 15 minutes), so give the live run about 30 seconds; if it isn't done, go to account A's recorded run.

## Questions you may get

- **"Is it really multi-agent?"** Yes: specialized agents, an orchestrator, and logged messages between them; one agent works on another's result. The order of steps is fixed on purpose: runs are predictable, cheap, and harder to manipulate. It isn't a group of autonomous agents talking freely, and we don't claim that.
- **"Why not one big prompt?"** Each agent gets short instructions and one answer shape, so its answer can be checked, retried or replaced by the rules on its own.
- **"What if the AI invents a skill?"** A quote that isn't in the CV is dropped, and an id that isn't on the skill list is sent back. It can still read too much into a real sentence, and the user can hide or dispute any skill.
- **"What if Gemini is down?"** The rules build a profile and matches without any AI; the laptop version also has a local model.

## Fallbacks, in order

1. **A prepared account** (the run already finished: the "recorded run").
2. **The laptop backup** (`docker compose up --build app`): no sleep, and Ollama answers when Gemini can't.
3. **The screen video** from the day before.
4. **Screenshots**: `docs/qa/screenshots/m10.8/`.

## After the demo

Delete the live account (Profile → no button yet: `POST /api/account/delete` from
`/api/docs`, USER_GUIDE §12), or leave it: the free database is the project's own.
