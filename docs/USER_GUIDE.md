# SkillGraph user guide

How to use SkillGraph, written for the people using it: students, recent graduates, and anyone trying the demo. It describes only what works today. Features still being built are listed at the end.

_Last updated: 2026-11-28, after M5.7 (background runs)._

> **For contributors:** update this guide in the same commit as any slice that changes what a user sees or does (CLAUDE.md, "Finishing"). See "Keeping this guide up to date" at the end.

---

## 1. Opening SkillGraph

SkillGraph isn't online yet (hosting is decided in M10.1). For now it runs on your own computer. The first-time setup (tools, cloning the repo, `.env`) is in the README, under "Getting started". After that, each time:

1. Start the database: `docker compose up -d db`
2. Start the backend: `cd backend && uv run uvicorn app.main:app --reload`
3. In a second terminal, start the frontend: `cd frontend && npm run dev`
4. Open **http://localhost:5173** in your browser.

## 2. Choosing your language

SkillGraph works in **English**, **French** and **Arabic**.

- Use the **Language** menu at the top of the page. Each language is listed in its own language: English, Français, العربية.
- The whole page switches at once. In Arabic it reads right-to-left: the menu moves to the left and the text lines up on the right.
- Your choice is remembered in this browser, so the next visit opens in the same language.
- Once you're logged in, your choice is also saved to your account. When you log in on another computer, SkillGraph switches to your account's language.
- On your first visit, SkillGraph uses your browser's language if it's one of the three, otherwise English.
- Numbers and dates follow your language's conventions, always with the digits 0–9.

## 3. Creating an account and logging in

Everything except the status page (section 7) needs an account. If you aren't logged in, SkillGraph shows the **Log in** page.

**Creating an account**
1. On the Log in page, next to "No account yet?", click **Sign up**.
2. Enter your email and a password of at least 8 characters.
3. Read the short **Your data** notice: what SkillGraph stores, what it's used for, and that deleting your account removes all of it.
4. Click **Sign up**. You're logged in right away. Your account gets the language the page is in.

**Logging in:** enter your email and password and click **Log in**. If you tried to open a page before logging in, you're taken back to it.

**Logging out:** click **Log out** at the top of the page.

There's no "forgot my password" email yet. If you lose your password, ask whoever runs your SkillGraph.

| Message (English) | What it means |
|---|---|
| Enter your email and password. | One of the two fields is empty. |
| This doesn't look like an email address. | Check the email for typos. |
| The password needs at least 8 characters. | Choose a longer password. |
| An account with this email already exists. | Log in instead, or use another email. |
| Wrong email or password. | One of the two is wrong. For your safety, SkillGraph doesn't say which. |
| SkillGraph can't be reached right now. Try again in a moment. | The backend isn't running (see section 7). |

## 4. The dashboard

After logging in you land on the **Dashboard** (also **Home** at the top of the page). It has four parts:

- **Skills**, **Opportunities** and **Gaps**: for now they only say what will appear there. Skills come next, then matching internships, then the skills you're missing.
- **Recent activity**: the last five CVs and repositories you added, with a link to **All sources**. If you haven't added any yet, a link takes you to **Sources** (section 6).

## 5. Your profile

Click **Profile** at the top of the page.

- **Name and headline:** fill them in and click **Save**. A headline is one line about you, such as "Computer science student looking for a data internship".
- **Education, Experience, Projects:** click **Add education** (or **Add experience**, **Add a project**), fill in the form and click **Save**. Fields marked * are required. A project needs a title and a description; its link must start with `http://` or `https://`.
- **Editing:** click **Edit** next to an entry, change it, and click **Save** (or **Cancel**).
- **Deleting:** click **Delete** next to an entry, then **Yes, delete**. This can't be undone.
- If something isn't right, a message shows under the field, for example "The end date is before the start date."
- Dates are shown as month and year. An entry with no end date shows "present".
- You can write entries in any language; each text is shown in its own direction, also in the Arabic interface.

**Changing your password:** at the bottom of the Profile page, enter your current password and a new one (at least 8 characters), then click **Change password**. You stay logged in. If the current password is wrong, the message says "That password isn't right." and nothing changes.

## 6. Adding your CV and GitHub

Click **Sources** at the top of the page.

**Your CV**
1. Under **CV**, choose a PDF or Word (.docx) file, in English or French.
2. Click **Upload CV**. A bar shows the file being sent, then "Reading the CV…".
3. When it says "CV added.", the CV appears under **Added so far**, with the language SkillGraph detected.

If the CV can't be used, the message says why: the file is too large, it isn't a PDF or Word file, it can't be opened (damaged or password-protected), or it has no text (a scanned paper CV). Every upload is kept; delete the ones you don't want.

**GitHub**
1. Under **GitHub**, read what SkillGraph will read: the public repositories of a username, their languages, README and dependency files, and how many commits are by that user. Only public data; SkillGraph never asks for your GitHub password.
2. Click **Allow GitHub import**.
3. Enter the GitHub username and click **Import repositories**. Each repository appears in the list, linked to its GitHub page. Importing again updates them.
4. **Withdraw consent** (then **Yes, withdraw**) deletes everything imported from GitHub. Your CV stays.

GitHub limits how often it can be asked. If it says "GitHub is limiting requests for now", try again later.

**Deleting a source:** click **Delete** next to it, then **Yes, delete**. A CV's file is deleted too. A deleted repository comes back if you import GitHub again.

## 7. Checking that SkillGraph is working

Open **http://localhost:5173/health** to see whether SkillGraph's parts are running:

| Message (English) | What it means | What to do |
|---|---|---|
| Checking the backend… | The page is asking the backend. | Wait a moment. |
| Backend and database are working. | Everything is ready. | Nothing. |
| The backend is running, but it can't reach the database. | The database isn't running. | Run `docker compose up -d db` (step 1 above), then reload. |
| The backend can't be reached. Is it running? | The backend isn't running. | Start it (step 2 above), then reload. |

## 8. Following an AI analysis step by step

When SkillGraph's AI agents analyse something for you, each analysis is a **run**. The run screen shows what happened, step by step.

- **For now** there's no button that starts a run or lists your runs. The screen opens from a run's own address, `/runs/<run id>`, and later features ("Build profile", "Find internships") will link to it.
- **Summary**: the task, the system that did it ("Several agents", "One agent" or "Rules only"), the status ("Running", "Succeeded", "Failed" or "Stopped"), and, if it didn't simply succeed, **Why it ended**. For example: "The AI analysis reached its limit of requests and was stopped.", with the step where it happened. Then the start and finish times, how many **AI requests** it made, and its **Tokens (in / out)** (how much text the AI read and wrote).
- **Timeline**: one row for each change in each step: which agent, the task, its status ("Waiting", "Working", "Done", "Failed", "Will retry"), the attempt number, and on the row that ends an attempt, its time, tokens and any error. "Will retry" means the AI service was busy or answered badly, and SkillGraph tries again after a short wait (at most 3 attempts).
- A run keeps going in the background, so you can leave the page and come back: the timeline shows the steps done so far. You can have **one run at a time**. If the server restarts during a run, the run ends with "The AI analysis was cut off because the server restarted. Start it again."
- You can only open your own runs. Any other address shows "This item no longer exists."

## 9. Coming later

These are planned (see `docs/MILESTONES.md`) but **not available yet**:

- Deleting your account from the screen (it works in the backend already)
- Seeing your skills, each linked to its evidence, with a status: claimed, demonstrated, assessed or unverified
- Matching your profile against curated internships, with an explanation of each match and each gap
- Recommendations for closing your skill gaps

---

## Keeping this guide up to date

- Write for a user, not a developer: say what they click and what they see, not how the code works.
- Each feature gets its own numbered section. When a feature from "Coming later" ships, move it into a section and remove it from the list.
- Describe only what works on `main`. Mark anything partial plainly ("for now…").
- Interface text quoted here is the English text from `frontend/src/locales/en.json`. If a quoted label changes there, change it here.
- Update the "Last updated" line with the date and the slice.
