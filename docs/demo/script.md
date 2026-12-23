# Demo script (M10.3)

About **10 minutes**, four personas, with a fallback for every step that can fail live.
The CVs are in `docs/demo/cvs/`, all made up. A, B and C are evaluation test profiles (regenerate with
`cd backend && uv run python ../scripts/demo_cvs.py`); D was written for this demo.
The internship postings are made up too: say so.

## The one idea to get across

**SkillGraph checks your CV against your code.** It reads the CV and up to 12 code files in each public repository, and shows which CV skills the code backs up, which nothing backs up, and which ones the CV forgot. Say the limit in the same breath: *code shows that a project uses a skill, not that the student understands it.*

## How it works

SkillGraph is an **orchestrated multi-agent system**: several AI agents, each with one job,
run by a plan in our own code (no agent framework). The demo shows it on real run pages:

```mermaid
flowchart LR
    CV[CV, GitHub, projects] --> R1[Fixed rules<br>find skills]
    CV --> P[Profile Agent<br>finds skills the rules miss]
    R1 --> E[Evidence Agent<br>judges what must be read]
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

| | CV | Who | What the demo shows | Expected result (rules; A, B and C rehearsed 2026-12-04, the same again on 2026-12-23) |
|---|---|---|---|---|
| **D** | `persona-d-cv-and-code-en.docx` (English) | Final-year student with a FastAPI repo and a team repo | **The CV against the code:** a skill nothing backs up, skills the CV forgot, a team repo | 23 skills (13 demonstrated); see "Persona D" below; 1 strong match, Backend Developer Intern (Python). **Not rehearsed on GitHub yet** |
| **A** | `persona-a-devops-en.docx` (English) | Final-year cloud and network student, AWS certificate, Terraform repo | The happy path: skills with their evidence, strong matches | 15 skills (6 demonstrated); **3 strong matches**: Cloud Engineer Intern (AWS), DevOps Intern, Stage – Ingénieur DevOps |
| **B** | `persona-b-web-php-fr.docx` (French) | Licence pro web, PHP/Laravel in an internship | French CV, then the **Arabic** interface: screens switch, quotes stay in French | 13 skills; **1 strong** (Développeur web Laravel), 2 partial (PHP/Symfony, software internship) |
| **C** | `persona-c-mobile-en.docx` (English) | Third-year student, Flutter repo, Kotlin only from a course | Few matches: **gaps and next steps** are the story | 10 skills; **1 partial** (Mobile Developer Intern, Flutter), the rest weak. The partial match says **Based only on what you describe** |

### Persona D: the CV and the code disagree

The CV (`persona-d-cv-and-code-en.docx`) lists Python, FastAPI, SQL, PostgreSQL, React, Django, Kubernetes and Git, and describes a library loans API and "Campus Eats (team of four)", "built in React".

The code comes from two made-up evaluation repositories: `library-loans-api` (`backend/eval/data/code_repos/c01.json`), the student's own, and `campus-eats` (`c07.json`), a team repo.

| On the Skills page | Skills | Why |
|---|---|---|
| **Backed by your code** | Python, FastAPI, SQL, PostgreSQL, REST API | Used in files the student has commits in |
| **Only on your CV** | Django, Git | No code shows Django. (Git is on GitHub by definition, but no file shows it: say so if asked) |
| ... only mentioned | React, Kubernetes | React is in a **teammate's** file; Kubernetes is only a plan in the README |
| **Missing from your CV** | Docker, pytest, unit testing, Express, MongoDB, Node.js, JavaScript | In the student's own files, four of them in the team repo |

React is the best moment: the CV says the team app was "built in React", so the skill reads *demonstrated* from that sentence, yet the student has no commit in the React file. The comparison shows it; the status doesn't change.

_This table was checked on 2026-12-23 by running the rules on these files directly, without GitHub or the website._

The numbers come from the rules. The AI agents give similar
matches; their measured quality is in `backend/eval/results/` (M9.2).

## The day before

1. On the demo site (https://skillgraph-qzec.onrender.com, or the laptop backup), create
   the four accounts (`demo-a@…`, `demo-b@…`, `demo-c@…`, `demo-d@…`, a password you'll remember).
   **Set account B's language to French before its AI runs**: the agents write in the
   account's language. For each: upload its CV, click **Build my profile**, then **Rebuild with the AI agents**,
   and on **Report**, **Find internships**. Wait for both runs to finish.
   These finished accounts are the **recorded runs**: if anything fails live, log into
   them and show the result (and the run page's step-by-step timeline). Accounts prepared
   before 2026-12-22 show the old, longer runs: run both again.
   For account D, first do step 2, import its GitHub username and add the team repo, then build.
2. **Prepare persona D's repositories** (once; they stay on GitHub): push the files of `c01.json` to a public
   repository on a GitHub account made for the demo, and the files of `c07.json` to a public repository on
   **another** account or an organization. In the team repo, commit the files marked `"authored": true` from
   the demo account and the others from a teammate's account. Both commit emails must be **linked to their
   GitHub accounts**: otherwise GitHub knows only one author, and every file counts as the student's.
   One commit of the demo account can carry a `Co-Authored-By` line of an AI tool, to show the AI credit.
   The files are extracts: the two apps don't run, they are only there to be read.
3. On account A, open both run pages and keep their addresses: **Skills → See how the agents
   worked** (Profile, Evidence) and the link on **Report** (Opportunity, Matching,
   Development). They are the architecture part of the demo.
4. Record a screen video of the whole path once (Windows: **Win+Alt+R** starts and stops
   the Xbox Game Bar recorder) as the last fallback.
5. Don't run evaluations with the demo's Gemini key that day (D-008: 500 requests a day).
6. Have the laptop backup ready: `docker compose up --build app` → http://localhost:8000.
7. For the plan beat (M16.3): as a platform admin, create one student activation code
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
| 0:30 | **Sign up** as a new user (persona D) | "Only an email and password; the privacy notice says what's stored." | Log into prepared account D. |
| 1:00 | **Sources** → upload `persona-d-cv-and-code-en.docx`; **Allow GitHub import**, import the demo username; add the team repo by its name (`owner/repo`) | "Public data only. It reads up to 12 code files a repository and checks who has commits in each. In a team repo, only the student's own files count. AI tools credited in commits are shown, as information." | Use account D (all already there). GitHub allows 60 requests an hour without a token. |
| 2:00 | **Skills** → **Build my profile** (rules, seconds). **Your CV and your code**: Django, then React, then Docker | "This is the point of SkillGraph. The code backs up FastAPI. Nothing shows Django: add a project, or be ready to explain it. React is in the team's code, but a teammate wrote it. And the CV forgot Docker and MongoDB." | Account D. |
| 3:00 | Open **FastAPI**: follow the link to the lines on GitHub | "Every skill points to its evidence. Code shows that the project uses the skill, not that the student understands it: that's still for the interview." | Show the quoted line without the link. |
| 3:30 | **Rebuild with the AI agents**; the run page opens and fills in as it works | "The orchestrator gives the CV to the Profile Agent, then sends the evidence it found to the Evidence Agent, several skills at a time. Every hand-off is a logged message, with its time and tokens." | Open account A's finished run page (the recorded run). |
| 4:30 | Log into prepared account **A**: **Opportunities** → the three strong matches, open one; then the **Find internships** run page and its **Report** | "The postings are made up for now. Each match says which required skills are shown, which are only claimed, and what's missing. Three other agents work here: one reads the postings, one explains the match, one suggests next steps. Each gets only what it needs and can't call anything, so an order hidden in a CV has nothing to act on. Python code checks every answer before it's saved." | Show the diagram above. |
| 6:00 | Log into prepared account **B**; switch to **العربية** | "The whole interface is right-to-left, but quotes from the French CV stay in French." Don't press **Match me with the postings** here: in a new language it replaces the agents' explanations with the rules'. | Laptop backup. |
| 7:00 | Log into prepared account **C**; **Report** | "Only one partial match, and it says *Based only on what you describe*, because this account has no GitHub: the report says which gaps matter most and gives concrete next steps." | Screenshot / video. |
| 8:00 | Account C: **Plan** → type the activation code → **Upgrade** | "Free plan: 3 AI analyses a week. Premium comes from a code during pilots; the limits rise at once. Card payment (Chargily) comes with a registered company." | Skip: the business-model slide says it. |
| 9:00 | Back to slides: the evaluation results | "We measured the agents against the fixed rules, and code reading on ten made-up students. The same kind of AI wrote the system and those tests, so read the numbers as a first check." | — |

**Timing.** In the dry run of 2026-12-14 (local app, no talking) every rules step answered within 5 s, so the times above are speaking time. The persona D steps (the GitHub import and the team repo) are new and **haven't been timed or rehearsed**. Since 2026-12-22 the Evidence Agent judges skills in batches: a profile takes about 4 AI calls instead of 19, and took about 22 s on average in a check that day (no saved result holds that number; it used to take minutes). The new version hasn't been rehearsed on the demo site yet. Gemini can still be slow or return errors (on 2026-12-14 a run was stopped after 15 minutes), so give the live run about 30 seconds; if it isn't done, go to account A's recorded run.

## Questions you may get

- **"Is it really multi-agent?"** Yes: specialized agents, an orchestrator, and logged messages between them; one agent works on another's result. The order of steps is fixed on purpose: runs are predictable, cheap, and harder to manipulate. It isn't a group of autonomous agents talking freely, and we don't claim that.
- **"Why not one big prompt?"** Each agent gets short instructions and one answer shape, so its answer can be checked, retried or replaced by the rules on its own.
- **"Can a student cheat?"** Yes, in part. Code can be written by an AI or by a teammate, if the student committed it, and a CV sentence still counts as evidence. SkillGraph shows what each skill rests on; it doesn't prove the student understands it. Only a person from a verified organization can mark a skill *assessed*.
- **"Are these real internships?"** No. The 33 postings are made up, written to look like typical ones.
- **"What goes to the AI?"** The CV's text and short code excerpts, only when the agents run. Lines that look like passwords are left out of the excerpts.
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
