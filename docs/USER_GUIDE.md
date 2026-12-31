# SkillGraph user guide

How to use SkillGraph, written for the people using it: students, recent graduates, and anyone trying the demo. It describes only what works today. Features still being built are listed at the end.

_Last updated: 2026-12-31 (M19, M20, M21): the Opportunities page lists the roles you fit; the dashboard suggests your next commit, one small change to a repository you already have; each match has a map, and the skill graph can put you in the centre. Before that (M18): SkillGraph reads code files from GitHub and compares your CV with your code; team repositories; skills and matches that rest only on what you describe have their own label, and employers see it if you agree._

> **For contributors:** update this guide in the same commit as any slice that changes what a user sees or does (CLAUDE.md, "Finishing"). See "Keeping this guide up to date" at the end.

---

## 1. Opening SkillGraph

**Online:** open **https://skillgraph-qzec.onrender.com**. If nobody has used it for a while, the first page takes about a minute to appear while the server wakes up. The online version uses Google's Gemini only: if Gemini's free daily allowance is used up, building a profile fails until the next day.

**On your own computer** (also the backup for demos), with Docker Desktop and `.env` set up: `docker compose up --build app`, then open **http://localhost:8000**.

**For development** (first-time setup in the README, under "Getting started"):

1. Start the database: `docker compose up -d db`
2. Start the backend: `cd backend && uv run uvicorn app.main:app --reload`
3. In a second terminal, start the frontend: `cd frontend && npm run dev`
4. Open **http://localhost:5173** in your browser.

**The menu** runs down the side of the screen once you're logged in (on a phone, across the top): the SkillGraph name (it takes you to your dashboard), a link with an icon for each page, **Log out**, and at the bottom the **Language** menu. Logged out, a slim bar at the top has the name and the language. Using the keyboard, the first **Tab** on a page shows a **Skip to content** link that jumps past the menu.

**Before you log in**, the first page explains SkillGraph: the problem it solves, how evidence works (Claimed, Described by you, Demonstrated, Assessed) and how your data stays yours, with **Create your profile** and **I already have an account**.

**Right after signing up**, three steps get you to your first profile, with a progress bar: **Upload your CV**, **Connect GitHub (optional)**, **See your profile** (**Build my profile** opens your skills). Each step can be skipped (**Skip this step**), and **Skip the setup** goes straight to the dashboard. Everything the steps do is also on **Sources** and **Skills** later.

## 2. Choosing your language

SkillGraph works in **English**, **French** and **Arabic**.

- Use the **Language** menu at the bottom of the side menu (at the top on a phone, or when logged out). Each language is listed in its own language: English, Français, العربية.
- The whole page switches at once. In Arabic it reads right-to-left: the side menu moves to the right and the text lines up on the right.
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

After **5 wrong passwords in 15 minutes** for one email (or 30 failed logins from one connection), SkillGraph says "Too many failed attempts. Wait 15 minutes, then try again." and refuses logins for that email until then, even with the right password. This slows down anyone trying to guess passwords.

**Logging out:** click **Log out** at the bottom of the menu.

| Message (English) | What it means |
|---|---|
| Enter your email and password. | One of the two fields is empty. |
| This doesn't look like an email address. | Check the email for typos. |
| The password needs at least 8 characters. | Choose a longer password. |
| An account with this email already exists. | Log in instead, or use another email. |
| Wrong email or password. | One of the two is wrong. For your safety, SkillGraph doesn't say which. |
| SkillGraph can't be reached right now. Try again in a moment. | The backend isn't running (see section 7). |

### Confirming your email and resetting your password

- After you sign up, SkillGraph emails you a link to **confirm your email** (in your language). Until you do, the dashboard reminds you, with **Send the link again**. SkillGraph sends nothing else to an address that isn't confirmed.
- **Forgot your password?** on the login page: enter your email, and if it has an account you get a link to choose a new password. The link works once, for 30 minutes. The page says the same thing whether or not the email has an account.

## 4. The dashboard

After logging in you land on the **Dashboard** (also **Home** in the menu). Its main parts:

- **Skills**: how many skills you have and the strongest few, with a link to **All skills**. Hidden skills and skills you said are wrong aren't counted. The bar and the line under it say how many are backed by your own work (demonstrated or assessed); skills that only you describe don't count there.
- **Opportunities**: your three best matches with their category, with a link to all of them. With no matches yet, a link takes you to **Opportunities** to make them.
- **Gaps and next steps**: from your latest report (section 11), the first next steps for your best match, and **Open the report**. Before your first report, it invites you to make one.
- **Your next commit**: one small change to a repository you already have, such as adding tests or a Dockerfile, with how many of your strong and partial matches it closes a gap in, and what SkillGraph needs to see for it to count. Fixed rules choose it, without AI. After you make the change, import your repositories again (section 6), build your profile and match yourself again: the next suggestion appears. If there is nothing to suggest, the card says why.
- **Recent activity**: the last five CVs and repositories you added, with a link to **All sources**. If you haven't added any yet, a link takes you to **Sources** (section 6).

## 5. Your profile

Click **Profile** in the menu.

- **Name and headline:** fill them in and click **Save**. A headline is one line about you, such as "Computer science student looking for a data internship".
- **Education, Experience, Projects:** click **Add education** (or **Add experience**, **Add a project**), fill in the form and click **Save**. Fields marked * are required. A project needs a title and a description; its link must start with `http://` or `https://`.
- **Experience is evidence:** an experience entry counts like the experience section of a CV. A concrete description ("Built a REST API with FastAPI") shows the skill as *demonstrated*; a vague one ("Familiar with Docker") only as *claimed*. Saving, editing or deleting an entry updates your skills at once; on the skills screen its quotes are labelled **Your experience**.
- **Education and evidence:** a typed degree isn't evidence of a skill on its own; it will count once a diploma or certificate backs it. Uploading them comes in a later version (the education form says so).
- **Editing:** click **Edit** next to an entry, change it, and click **Save** (or **Cancel**).
- **Deleting:** click **Delete** next to an entry, then **Yes, delete** (the red button). This can't be undone.
- If something isn't right, a message shows under the field, for example "The end date is before the start date."
- Dates are shown as month and year. An entry with no end date shows "present".
- You can write entries in any language; each text is shown in its own direction, also in the Arabic interface.

**Changing your password:** at the bottom of the Profile page, enter your current password and a new one (at least 8 characters), then click **Change password**. You stay logged in. If the current password is wrong, the message says "That password isn't right." and nothing changes.

### Privacy: sharing your profile with employers

Click **Privacy** in the menu.

- **Sharing with employers** is **Off** at first: no employer sees you. Choose **Skills only** (your skills, their status and confidence, whether only you describe a skill, your field of study; never your name) or **Skills and evidence** (also what each skill rests on, for example "GitHub repository, 2026", never quoted). Tick the consent box, then click **Save**. It applies at once.
- **If the text changed since you agreed**, the page says so and what is new. Until you agree again, you keep sharing what you agreed to before, without the new detail. To agree, tick the box and click **Save**.
- Choosing **Off** and saving hides you at once and cancels pending contact requests.
- **Who viewed your profile** lists each employer that saw you in its search results or opened your profile in the last 12 months, how many times, and the last time. You see the employer, not which of its members looked.
- **Contact requests** (from the link on the Privacy page, or **See the request** in Notifications): each employer's message, the posting it's about, and until when you can answer. To **Accept**, tick "Share my name and email with this employer" (and, if you want, "Also share my GitHub profile"). **Decline** shows the employer only that there was no answer. After accepting, **Stop sharing my details** hides them from that employer in SkillGraph; it can't recall what they already copied. Unanswered requests expire after 30 days.

## 6. Adding your CV, GitHub, certificates and portfolio

Click **Sources** in the menu.

**Your CV**
1. Under **CV**, choose a PDF or Word (.docx) file, in English or French.
2. Click **Upload CV**. A bar shows the file being sent, then "Reading the CV…".
3. When it says "CV added.", the CV appears under **Added so far**, with the language SkillGraph detected.

**Your LinkedIn profile works too.** On LinkedIn, open your profile, choose **More → Save to PDF**, and upload that file here, like a CV. SkillGraph recognises it and lists it as **LinkedIn export**; its Top Skills, Experience, Education and Certifications are read like the same parts of a CV. SkillGraph never connects to LinkedIn itself.

If the CV can't be used, the message says why: the file is too large, it isn't a PDF or Word file, it can't be opened (damaged or password-protected), or it has no text (a scanned paper CV). Every upload is kept; delete the ones you don't want.

**GitHub**
1. Under **GitHub**, read what SkillGraph will read: the public repositories of a username. Only public data; SkillGraph never asks for your GitHub password. What it reads is listed below.
2. Click **Allow GitHub import**.
3. Enter the GitHub username and click **Import repositories**. Your 10 most recently updated repositories appear in the list, linked to their GitHub pages. Importing again updates them. Importing **another username** replaces the first one: SkillGraph asks first, then deletes the earlier repositories, including the team repositories you added.
4. **Withdraw consent** (then **Yes, withdraw**) deletes everything imported from GitHub: the repositories, the copies of their files and the evidence found in them. Your CV stays. It also clears what the AI agents wrote (see *What is cleared* below).
5. Then build your profile again (section 8): importing alone doesn't read the skills.

*If the consent text changes*, SkillGraph asks you again: it says what's new and shows the text with **Allow GitHub import** and **Withdraw consent**. Until you choose, what you imported stays, nothing new is read from GitHub, and the weekly update of GitHub is paused.

*What is cleared.* Deleting a repository, withdrawing consent or importing another username also clears what the AI agents wrote since you allowed GitHub, because it may quote your repositories: the explanations of your evidence, the matches in your report, and the content of the runs' steps. The matches the agents explained are recalculated by the fixed rules. The list of runs stays, with each step's status and times, and so do your skills, unless what you deleted was their only evidence; a skill that loses some of its evidence can change status. SkillGraph says this before you confirm. Run the AI analysis again afterwards (**Rebuild with the AI agents**, then **Find internships again**).

*What is read in each repository:*
- its languages, topics, README and dependency files (such as `requirements.txt`);
- **up to 12 code files**, chosen by SkillGraph: source code, notebooks, and configuration files such as a Dockerfile. Installed, generated and very large files are left out. In a repository with several contributors, or with commits linked to no GitHub account, it can be fewer;
- **who wrote them:** how many commits are yours, and whether you have commits in each of those files;
- **a language only your teammates wrote** doesn't count for you, even in a repository on your account. If some files of that language couldn't be read or checked, or the repository has commits linked to no GitHub account, SkillGraph can't be sure and the language still counts;
- the messages of your last 100 commits, only to see whether they credit an **AI tool** (for example "Co-Authored-By: Claude"). Your sources keep only the counts and the tools' names. SkillGraph also keeps a copy of GitHub's answers, messages included, so that it asks GitHub less often; withdrawing consent or deleting your account deletes it.

A **fork** never counts, and its files aren't read.

*Team repositories.* If your team's repository is on someone else's account, add it by its name (`owner/repo`) or its github.com address, after importing your own username. You can add up to 5.
- It must be public, not a fork, and have commits linked to your GitHub account. Otherwise the message says which of these is missing; put it right and you can try again at once.
- **Only the files you have commits in count for you.** A teammate's file never shows a skill of yours, and the repository's languages don't either: they're the whole team's.
- Importing again and the weekly update refresh it. To remove it, delete it from the list; it doesn't come back by itself.

*For each repository* the list shows whether it's yours or a team repository you added, how many of the commits are yours, how many code files were read and how many of them count as yours, and which AI tools your commit messages credit, if any. A fork is marked as one. "Import again to read its code" means the repository was imported before SkillGraph read code. The AI credit is **information only**: it never changes a skill.

*What SkillGraph can't see:* private repositories, and code beyond the files it read. If all the commits of a repository are linked to your GitHub account, SkillGraph treats all of it as yours. If some are linked to **no** account, it can't tell whether they're a teammate's or your own (for example from a computer set up with another email address): only the files where you have a linked commit count as yours. To fix that for your own commits, add that email address to your GitHub account, then import again after a few hours.

*What is stored and sent to the AI.* SkillGraph stores a copy of the files it read (long ones are cut). The fixed rules read them without any AI. When you use **Rebuild with the AI agents**, SkillGraph sends the AI model short excerpts of the code whose use isn't clear: the line that shows a skill and a few lines around it, with the file's name, never the whole repository. Lines that look like a password or a key are left out of quotes and excerpts. When the agents compare you with internships, it sends quotes of the evidence, including lines of the code, the README and the dependency files. SkillGraph doesn't show employers your code or your repositories' names, unless you choose to share your GitHub profile (when you accept a contact request) or your practical tasks (**Self-test answers** on **Profile**).

GitHub limits how often it can be asked. If it says "GitHub is limiting requests for now", try again later.

**Certificates**
1. Under **Certificates**, choose a PDF or a photo (PNG or JPEG) of a course certificate or certification. If it backs a degree or a job you typed in your profile, pick it under **Backs this entry**.
2. Click **Add the certificate**. SkillGraph reads its title, issuer and date, and its credential link if it has one. Skills come from the **title** only ("Python for Data Science" adds Python); your name, the issuer and the link never add a skill.
3. If the link is on **Credly, Coursera or Udemy**, SkillGraph opens the issuer's page and checks it shows your name (the display name in your profile) and the certificate's title. The list then says **Link checked**, **Name or title differs on the issuer's page**, or **Link not checked** (another site, or the site didn't answer). A checked link makes the skill more certain; a certificate is still a claim, never "assessed".

**Portfolio website**
1. Under **Portfolio website**, read what SkillGraph reads: the public pages of your site (the home page and a few project pages at most), following its robots.txt.
2. Click **Allow**, type the full address (starting with `https://`) and click **Import**. The site appears in the list, linked to its address. Importing again updates it.
3. **Withdraw consent** (then **Yes, delete**) deletes the imported portfolio.

**Weekly update.** Under **Weekly update**, the box **Read my GitHub and portfolio again each week and update my profile** is on by default. Untick it to stop; it's saved at once.

**Deleting a source:** click **Delete** next to it, then **Yes, delete**. A CV's file is deleted too. A repository of your own can come back at the next import or weekly update; one you added by name doesn't. Deleting a repository also clears what the AI agents wrote (see GitHub above).

**Profile updates.** The dashboard's **Recent profile updates** shows the last skills that changed: added (with their status and confidence), removed (no evidence left), or went up or down, with why (a new or changed source, the weekly update, a self-test, a removed source, a rebuild) and when. **See all updates** opens the full list, 20 per page. Updates don't record where the evidence came from, so "demonstrated" there can also mean a skill that only you describe; a sentence under the list says so.

## 7. Checking that SkillGraph is working

Open **http://localhost:5173/health** to see whether SkillGraph's parts are running:

| Message (English) | What it means | What to do |
|---|---|---|
| Checking the backend… | The page is asking the backend. | Wait a moment. |
| Backend and database are working. | Everything is ready. | Nothing. |
| The backend is running, but it can't reach the database. | The database isn't running. | Run `docker compose up -d db` (step 1 above), then reload. |
| The backend can't be reached. Is it running? | The backend isn't running. | Start it (step 2 above), then reload. |

## 8. Your skills and their evidence

Open **Skills** in the menu.

- **Build my profile** reads all your sources (CV, GitHub repositories, projects) and lists the skills it finds. Press it again after adding or changing a source.
- Skills are grouped by status, strongest first: **Demonstrated** (shown by work you did), **Described by you** (your CV, your website or what you typed in SkillGraph describes concrete work with it, but nothing else shows it), **Claimed** (you say you have it), **Unverified** (only a hint). Each shows its **confidence** (low, medium or high).
- **Described by you** isn't an accusation: work you can't share looks the same. A repository whose code uses the skill can support it. A project, an experience or a skill you type in SkillGraph, and the text of your own website, count like your CV, so they don't change the label. Your matches and scores don't change. If you share your profile, employers read "described by the candidate", once you have agreed to the sharing text that says so (Privacy page).
- Click a skill to see **Why** it has its status, and every piece of **Evidence**: the exact words from your CV or repository, where they come from (for example "CV project"), and whether they support the skill or are weak, with the reason. Quotes are shown exactly as written, in their own language, whatever language you use SkillGraph in.
- Evidence from **code** shows the file, the line and the code itself; the file's name opens those lines on GitHub (a notebook opens without a line). An import that is never used, an almost empty source file, a starter file nobody changed, a teammate's file and a language only your teammates wrote are only weak hints.
- You can't change a status: it follows from the evidence. But you can:
  - **This is wrong**: mark the skill as disputed (the screen then says "You said this is wrong"). Press **It's right after all** to take it back.
  - **Hide**: the skill moves to **Hidden skills** and isn't used. **Show again** brings it back.
  - **Your note**: write a note and press **Save note**.
- Building again keeps what you hid, disputed or noted.
- **Rebuild with the AI agents** builds your profile with SkillGraph's AI agents instead of the fixed rules. They read your CV and projects, find skills the rules miss (for example a skill you describe without naming it), and judge what has to be read: the sentences, and code whose use isn't clear (used once, in a very short file, or in a starter file you changed a little). The fixed rules decide the facts: education lines, packages, README mentions, language shares and clear code. If there is nothing to read (for example only repositories with clear code), no AI is used: the run's page says so, and the skills screen says **Built by the fixed rules**. It runs in the background and opens the run's page, which fills in step by step; when it ends, **What changed** lists, by name in your language, the new skills, the ones no longer found (shown by their short code, since they're no longer in your profile) and the ones whose status or confidence moved, with **See your skills**. If the AI couldn't check some skills (for example the model stopped answering), the rest of the analysis is still saved: those skills are judged by the fixed rules instead, and **What changed** lists them. You can run one analysis at a time.
- The skills screen says who built your skills (**Built by the fixed rules** or **Built by the AI agents**), with **See how the agents worked** to open the run. Under each piece of evidence the agents judged, **AI agent:** gives their one-sentence explanation. A piece the rules decided has only its reason.

- **See them as a graph** opens the skill graph (next part).

### Your CV and your code

On the Skills page, **Your CV and your code** compares the two, in three lists:

- **Backed by your code:** skills on your CV that your code uses. Keep them on your CV.
- **Only on your CV:** skills on your CV that no code shows. Add a repository whose code uses them, or be ready to explain them in an interview. Skills your repositories only mention (in a README, a package list or a teammate's file) are named apart: "Your repositories mention these, but no code shows you using them".
- **In your code but missing from your CV:** skills to add to your CV.

Good to know:
- **Code shows that a project uses a skill, not that you understand it.** An interviewer may ask.
- "Only on your CV" isn't a reproach: your code may be private, or in a file SkillGraph didn't read. It never changes a skill's status or a match.
- Skills code can't show (languages you speak, communication, wide fields) aren't listed, and neither are hidden skills and those you said are wrong.
- With no repository imported, the section invites you to connect GitHub. After an import, it asks you to build your profile again first.
- Only you see this comparison; employers don't.

### Your skill graph

The skill graph shows your skills as a picture: what they belong to, and where their evidence comes from.

- **Columns:** your sources on one side (CV, GitHub repositories, projects), your skills in the middle, and the wider groups they belong to on the other side, for example **PostgreSQL → SQL → Databases**. In Arabic the picture reads from right to left.
- **Colour** shows a skill's status (the same colours as on the skills screen; a dotted edge means that only you describe the skill); **size** shows its confidence: the bigger, the more confident. Hidden skills aren't shown.
- **Select** a skill, group or source (click it, or reach it with Tab and press Enter) to see its details beside the graph: for a skill, the groups it belongs to and its full evidence card, where you can correct it as usual; for a group, your skills in it; for a source, the skills it supports.
- Use the **+** and **−** buttons, or the mouse wheel, to zoom; drag the background to move around; the square button shows the whole graph again.
- The dashboard shows a small picture of your strongest skills in this graph; **Explore your graph** opens the full one.
- **You in the centre** puts you in the middle with your skills around you. The closer a skill is, the better it is supported: assessed and demonstrated skills first, then those only you describe or claim, then unverified ones. Your sources are around the outside.
- Selecting something also lights up what it is connected to, and dims the rest: select a skill to see which sources stand behind it.
- **List** shows the same information as text, skill by skill (useful with a screen reader, or on a small screen). **Graph** goes back to the picture.

## 9. Following an AI analysis step by step

When SkillGraph's AI agents analyse something for you, each analysis is a **run**. The run screen shows what happened, step by step.

- **Rebuild with the AI agents** on the skills screen (section 8) and **Ask the AI agents** on a match (section 10) start a run. There's no list of your runs yet.
- **Summary**: the task, the system that did it ("Several agents" or "Rules only"), the status ("Running", "Succeeded", "Failed" or "Stopped"), and, if it didn't simply succeed, **Why it ended**. For example: "The AI analysis reached its limit of requests and was stopped.", with the step where it happened. Then the start and finish times, how many **AI requests** it made, and its **Tokens (in / out)** (how much text the AI read and wrote).
- **Timeline**: one row for each change in each step: which agent, the task, its status ("Waiting", "Working", "Done", "Failed", "Will retry"), the attempt number, and on the row that ends an attempt, its time, tokens and any error. "Will retry" means the AI service was busy or answered badly, and SkillGraph tries again after a short wait (at most 3 attempts).
- A run keeps going in the background, so you can leave the page and come back: the timeline shows the steps done so far. You can have **one run at a time**. If the server restarts during a run, the run ends with "The AI analysis was cut off because the server restarted. Start it again."
- You can only open your own runs. Any other address shows "This item no longer exists."

## 10. Opportunities: how your profile matches each internship

Open **Opportunities** in the menu.

- **Roles you fit** lists the kinds of entry-level job your skills are closest to (backend developer, data analyst…), best first. Each says how well it fits in words, the skills you have, the required ones to work on, and your internships of that kind once you've been matched. **Show all roles** shows the rest. The roles and their skills are a short list written by SkillGraph's team, so take them as a direction to explore. A role only appears when you have its main skill.
- **Match me with the postings** compares your profile with every internship in SkillGraph, using the fixed rules. (The 33 internships that come with SkillGraph are made up, written to look like typical ones.) It takes a moment. Press it again after your skills change.
- Each internship shows its category: **Strong match**, **Partial match** or **Weak match** (never a percentage: the category helps you decide, it doesn't decide for you). Then **Required skills covered: 4 of 5** (or that the posting doesn't say which skills are required: then it's never a strong match), the skills **You have**, and the ones **To work on**. The strongest matches come first.
- **Based only on what you describe** next to a match means that only your CV, your website or what you typed in SkillGraph supports the required skills you have for it: no code, uploaded certificate or self-test. It doesn't change the category. Opening the match says what you can do about it.
- Hidden skills, and skills you said are wrong, aren't used. A skill can still be covered by a narrower one you have: a Django project covers a posting asking for Python.
- Click an internship to open its match:
  - **The match as a map**: your sources, the skills the posting asks for, and the posting, joined by lines. A dashed box is a skill missing from your profile. Select a box to light up what it is connected to, and select it again to stop. The lists below say the same in words;
  - every skill the posting asks for, in four groups: **Matched**, **Covered by an alternative** (the posting accepts another skill you have, as in "Symfony, or Laravel"), **To strengthen** (you have it, but the evidence is weak) and **Missing**. Required skills come first; nice-to-have ones say so;
  - for each skill you have, the evidence it rests on, quoted exactly as written; for each missing one, **The posting asks for:** and the posting's own words;
  - **Why**: for the fixed rules, how many required and nice-to-have skills you have, which are missing, and the studies or experience the posting asks for;
  - **See the posting** opens the original posting, when SkillGraph has its address.
- **Ask the AI agents** has SkillGraph's AI agents look at this internship again. They read the posting's "or" requirements and level, and write a short explanation and one next step in your language. It runs in the background and opens the run's page; when it succeeds, **See the match** brings you back to the match, now marked **Matched by the AI agents**, with their explanation and whether your level fits. It can take a minute, and you can run one analysis at a time.
- Matching again with **Match me with the postings** updates every match. One the AI agents explained is kept while it's still true; it's replaced when your skills for that posting, or what the posting asks for, have changed, or when you've switched the language since (ask the AI agents again to get it in the new one).
- When a posting closes (its last day passed, or the employer withdrew it), your match with it stays in the list, marked **Closed: this posting no longer takes applications**, without the link to apply.

### Searching all postings

On **Opportunities**, **Search all postings** opens the search.

- **Words** looks in the title, company, place and text of each posting, and in the names of the skills it asks for, in any of the three languages (accents and capitals don't matter).
- Narrow it down with **Asks for one of my skills**, **Place**, **Work mode** (remote, hybrid, on site), **Type** (internship or junior job), **Language of the posting** and **My match** (strong, partial, weak). Press **Search**; **Clear the filters** shows everything again.
- Each result shows your match when you've been matched with it (click the title to open the match), or **Not matched yet** with a link to the posting.
- 20 results per page: **Previous** and **Next**.
- The page address keeps your search: bookmark it or send it to someone, and it opens the same search.

### Notifications: new postings that match you

- When new postings arrive, SkillGraph checks them against your profile. Those that match you **strongly** appear under **Notifications** in the menu, which shows how many you haven't read.
- **Notifications** lists them, newest first, with **New** on unread ones and **See the posting**. **Mark all as read** clears the count.
- **Preferences:** turn the in-app notices off, or also get a **weekly email** (only once your email is confirmed). Each email has a link to stop it, which works without logging in.

## 11. Your report: best internships, gaps and next steps

**Report** (at the top of the page) puts everything on one page you can print: your skills, the internships that fit you best, what's missing for each, and what to do next.

- **Find internships** starts SkillGraph's AI agents. First the fixed rules compare your profile with every internship. Then the AI reads the five best postings more closely, and matches you with the three best. Finally it suggests next steps for what's missing. This runs in the background and can take a few minutes. The page shows which part it's in and updates by itself, and **See every step of the run** opens the step-by-step view (section 9). You can run one analysis at a time.
- When it's done, the report shows:
  - **Your skills**, grouped by status (demonstrated, described by you, claimed, unverified);
  - **Your best matches**, strongest first: each internship's category (with **Based only on what you describe** when that's the case) and a one-line summary;
  - **Gaps**: each skill that's missing or needs strengthening, required ones first;
  - **Next steps** for the most important gaps: a small project that would show the skill, how to present it, and learning resources. Every link comes from SkillGraph's own checked list, never from the AI. When the AI couldn't write a next step, you still get the resources ("Suggested resources from SkillGraph's list").
- The AI's sentences are written in the language your account had when you ran it. Change your language and press **Find internships again** to get them in another one.
- **Print** prints the report without the menu and buttons, with each link's address written out, in any of the three languages (Arabic prints right to left).
- If you delete GitHub data after making a report, its matches are cleared and the page says so: press **Find internships again**. If you delete it while the run is going, the run's results aren't kept.
- If a run doesn't finish, the page says why and lets you try again. Your previous matches stay as they were.
- The matches it made also appear in **Opportunities**, marked **Matched by the AI agents**.

## 12. Self-tests: practising a skill

On **Skills**, open a skill and click **Take a self-test**. Self-tests exist for the 20 skills internships ask for most (Python, SQL, Docker, Git and others); for other skills the page says there isn't one yet.

- **Before you start**, the page shows the rules: 6 questions chosen at random (2 easy, 2 medium, 2 hard), **9 minutes** in total, and you pass with **at least 5 correct answers**. You can make 3 attempts in 30 days; after a result that isn't a pass, the next attempt is possible 24 hours later.
- **Choose the language of the questions**: English or French (questions don't exist in Arabic). If SkillGraph is in English or French, that language is chosen for you; in Arabic, you pick one. Everything around the questions stays in your interface language.
- **Answer** by choosing one option per question (the keyboard works too: Tab between questions, arrow keys between options). A timer shows the time left. The clock is kept by the server: leaving or reloading the page doesn't stop it, and **Continue the self-test** brings you back to the same questions. At zero, your answers are sent by themselves.
- **Your result** shows **Passed** or **Not passed**, your score, and for each question your answer, whether it was right and an explanation. It doesn't show which option was right when you were wrong, so the questions keep their value for later attempts.
- **What it does to your profile:** a self-test is **practice, not supervised**. A pass adds a **Self-test** piece of evidence: the skill becomes at least **Claimed** and gains confidence, but never **Demonstrated** or **Assessed**. A result that isn't a pass never lowers anything ("The skill keeps its status"). If the AI agents built your profile, a self-test changes only the tested skill: your other skills keep the agents' judgements and explanations. Only a person from a verified employer or university can confirm a skill as **Assessed** (next part).
- Answers sent after the time ran out count as not passed ("Time's up").
- In **your report**, a next step for a skill that has a self-test you haven't passed yet shows **Practise with this skill's self-test**, which opens it.

### When a person confirms a skill: Assessed

A self-test is practice. **Assessed** means a person checked: someone from a verified employer or university used SkillGraph's quizzes and tasks, in whatever way they chose (a live session, questions about your answers), and confirmed the skill.

- They can only do this if you share your profile with employers (they find you by your skills, without your name).
- Your skill then shows **Assessed**, and its evidence reads **Assessed · confirmed by <organization> · <month>**.
- The confirmation is listed under **Sources** as **Confirmation by an organization**. Delete it there if you don't want it: the skill is no longer Assessed.
- **Self-test answers** (on **Profile**): tick the box to let organizations that check your skills see your self-test answers and the code you submitted. It's off by default, and you can untick it at any time.

## 13. Practical tasks: writing code that tests check

Some skills (Python, SQL, REST APIs) also have a **practical task**. On a skill's self-test page, click **Or do a practical task**.

- **Before you start**, the page shows the rules: 5 automated tests check your code, and all must pass; you have **7 days** and can check as often as you like within them; 2 attempts in 30 days. Like a self-test, it's **practice, not supervised**: a pass shows as **Self-test** evidence (the skill becomes at least **Claimed**), never **Assessed**.
- **You need a GitHub account on your profile**, with permission for SkillGraph to read it (the **Sources** page).
- **Choose the language** of the statement (English or French), then **Start the practical task**.
- **Do the task:** **Open the starting files on GitHub** and choose **Use this template** to create your own copy on your account. Write your code in the file named on the page (only that file: changing the tests or the `.github` folder makes the result not count). Push your code: GitHub runs the tests by itself.
- **Check:** enter your repository (`your-name/your-repo`) and press **Check my repository**. SkillGraph reads the result on GitHub; it never runs your code. While GitHub hasn't finished, the page checks again by itself every 15 seconds. If it isn't a pass, the page says why (for example "Some tests failed" or "Some files differ from the starting files") and which files; fix your code, push, and **Check again**.
- When all tests pass, the page shows **Passed** and the skill gets its self-test evidence.

## 14. For employers: publishing postings

Open **Organizations** in the menu.

- **Create an organization**: give its name and kind (employer, university or training center). You become its admin. It shows **Waiting for verification** until SkillGraph's team checks it.
- Once your employer organization is **Verified**, open **Postings** under it and fill in the form: title, internship or junior job, the description (the skills, studies and experience you ask for: students are matched on this text), its language (English or French), and optionally the place, a link and the last day to apply. **Send for review**.
- Each posting shows its status: **Waiting for review**, **Published** (students see it and are matched with it), **Rejected** with the reason, **Withdrawn**, or **Closed** (the last day to apply has passed).
- **Edit** changes a posting and sends it back for review: students don't see it until it's published again. **Withdraw** removes it from students at once; it can't be published again.

### Finding candidates

Only for a **Verified** employer: under your organization, open **Find candidates**.

- Type a skill's name, pick it from the suggestions and click **Add** (up to 10). Optionally raise **Status at least** and **Confidence at least**, then **Search**. You see only students who chose to share their profile, each as a code such as `C-1A2B3C4D5E`, never a name: their studies and skills, with status and confidence. **Described by the candidate** instead of **demonstrated** means that only their CV or what they typed describes the work. The filter "demonstrated" includes these skills. A candidate who hasn't agreed to share this detail shows as demonstrated.
- **Open the profile** shows the full card. If the student shares evidence too, each skill lists what backs it, for example "GitHub repository, March 2026: Code in the candidate's repository really uses it.", never quoted. **Back to the search** returns to the same results.
- **Ask to get in touch**: write a message (up to 1000 characters), optionally pick the posting it's about, and **Send the request**. One request per candidate can wait at a time.
- **Contact requests sent** lists your requests: **Waiting for an answer**, **Accepted** with the student's name and email (and GitHub if they chose to share it), or **No answer**. A decline, an expired request and a withdrawn contact all read **No answer**.
- **Compare**: tick 2 to 5 candidates in the results, choose one of your published postings and click **Compare**. Each candidate is shown in the order you picked, never ranked: the match category, whether their level fits, the AI's explanation (or the rules' summary when the AI's text couldn't be used) and the skills matched or missing, saying which ones only the candidate describes. It can take a minute.

## 15. For SkillGraph's team: moderation

Platform admins see **Moderation** in the menu (others don't).

- **Organizations to verify**: **Verify** lets an employer publish postings.
- **Postings to review**: read the full text, then **Publish** it, or pick a **Reason** (spam, looks like a scam, not an internship or junior job, incomplete, already published, other reason) and **Reject**. The employer sees the reason.
- You can't verify or review your own organization.

## 16. For universities and training centers: the dashboard

Create your institution under **Organizations** (kind: university or training center). Once SkillGraph's team has verified it, open **Dashboard**.

- **Groups and invite codes:** create a code per group (for example "M2 Computer Science 2026") and give it to the students. Students who enter it and agree are linked; **Linked** shows how many, once there are at least 10.
- **What you see:** only figures about groups of linked students, never a person. Any figure about fewer than 10 students reads **too few students**, and a group under 10 shows nothing yet. Some figures that are 10 or more can also be hidden, when showing them would let someone work out a smaller group.
- **Filters:** choose a **Group** (or all linked students) and up to 5 **postings** to compare with, then **Show**. The page address keeps the view, so you can share it.
- **Students per skill, by status:** a chart (claimed, demonstrated, assessed; grey hatching where the status is hidden) and the same figures in a table.
- **Gaps for each posting:** how many students have each skill it asks for, need to strengthen it, or miss it.
- **Training suggestions:** with at least one posting chosen, **Suggest training** asks SkillGraph's AI for up to 5 suggestions from these figures (it never sees a student). Each says why, with the figures; when the AI's text didn't match the figures, only the figures and resources are shown.
- **Export CSV** downloads the figures; **Print or save as PDF** opens your browser's print window (choose "Save as PDF").

## 17. Plans and limits

Everyone starts on the **free** plan. Building your profile with the rules, matching, the report and self-tests are never limited. The free plan has these limits:

| For | Limit | Free | Premium |
|---|---|---|---|
| Students | AI analyses (profile or internships) per week | 3 | 30 |
| Students | Uploaded documents (CVs, LinkedIn exports, certificates) | 5 | 50 |
| Employers | Postings waiting for review or published | 2 | 25 |
| Employers | Contact requests per week | 10 | 100 |

Weeks start on Monday at 00:00 (UTC). When you reach a limit, SkillGraph says so; deleting a document or withdrawing a posting frees a place. Universities and training centers have no limits during the pilots.

**Seeing your plan and upgrading.** Open **Plan** in the menu: it shows your plan, each limit with how much you've used and when it resets, and a field for an **activation code** (for example `SG-7KQ2-M9XD`). During the pilots there is no card payment in the app: SkillGraph's team or your university gives you a code. Type it and press **Upgrade**: you are premium at once, for the number of days the code gives (a second code adds its days to the end). If you administer an employer organization, its plan is on the same page with its own code field; organization codes and student codes aren't interchangeable.

**For SkillGraph's team:** a platform admin creates codes with `POST /admin/activation-codes` (in the API page at `/docs`): who they're for (`student` or `organization`), how many days, how many uses, and how many codes.

## 18. Coming later

These are planned (see `docs/MILESTONES.md`) but **not available yet**:

- Deleting your account from the screen (it works in the backend already)
- Entering your institution's invite code from the screen, as a student (it works in the backend already)
- A full explanation of each gap, on its own page
- Screens for universities to confirm skills (it works in the backend already)

---

## Keeping this guide up to date

- Write for a user, not a developer: say what they click and what they see, not how the code works.
- Each feature gets its own numbered section. When a feature from "Coming later" ships, move it into a section and remove it from the list.
- Describe only what works on `main`. Mark anything partial plainly ("for now…").
- Interface text quoted here is the English text from `frontend/src/locales/en.json`. If a quoted label changes there, change it here.
- Update the "Last updated" line with the date and the slice.
