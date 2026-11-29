# Test profiles

The inputs every version of SkillGraph is evaluated on (M1.5). Each system (rules, single agent, multi-agent) reads the same profiles, and its output is compared with the labels in `../labels/` (M1.6).

**Everything in this folder is made up.** No real person's CV or GitHub is committed (D-013).

## Format

One JSON file per profile, `<id>.json`, read by `eval/profiles.py` (`load_profiles()`):

| Field | What it is |
|---|---|
| `id` | `p01`, `p02`, … Same as the file name. |
| `language` | Language of the CV: `en` or `fr` (D-030). The systems answer in this language too (T-213). |
| `level` | `l2`, `l3`, `bachelor`, `bootcamp`, `master`, `recent_graduate`, `bts`. |
| `focus` | The kind of software role the profile leans towards (D-032: software engineering only). |
| `evidence` | How much there is to read: `cv_only`, `cv_and_some_github` (one repo, or repos that are mostly forks), `cv_and_rich_github` (several owned repos). |
| `about` | A note for the team saying what the profile is there to test. **Never given to a system.** |
| `cv_text` | The CV as plain text, like the text the CV upload extracts (M3.5). |
| `github` | `null`, or the made-up `username` and its `repos`, each exactly in the shape the GitHub import returns (`RepoInfo` in `app/ingestion/github_repos.py`). The eval reads them from here and never calls GitHub. |

## How they were written

- Written by Claude Code (M1.5) to look like real student CVs in software engineering: different fields (backend, front end, data, ML, DevOps, mobile, security, embedded, testing, games, networks), levels (second-year to recent graduate, a bootcamp, a BTS) and amounts of evidence.
- They were written **from what real CVs look like, not from what the rule-based finder recognizes**. The headings vary on purpose ("Skills", "Technical Skills", "Compétences techniques"…), and some evidence is meant to be hard: vague mentions ("familiar with", "exposure to", "notions de"), things the person only wants to learn, skills that appear only in a course name, forks, a repo where a language is under 10 %, an old repo, and work done at a company with no public code.
- **No contact details:** each CV starts with `Candidate P01` instead of a name, and has no email, phone, address or links. Companies and schools are described ("regional retail company") rather than named. A test checks for emails, phone numbers and links.
- **GitHub usernames** are `skillgraph-fake-<id>`. They are made up and are never fetched. Repo owners equal the username, as in a real import, and language shares are computed exactly as the import computes them (a test checks this).
- **11 in English, 6 in French.** None are in Arabic and none mix languages: CVs are English or French only (D-030), and one profile is in one language (T-213). See T-231.

| id | lang | level | focus | evidence | repos | what it tests |
|---|---|---|---|---|---|---|
| p01 | en | l3 | backend | cv_and_rich_github | 3 | Python backend student with two strong owned repos and one fork; CV project and repos back the same skills. |
| p02 | en | master | data_science | cv_and_some_github | 1 | Data science master's student; notebooks repo, internship with concrete pandas/scikit-learn work, R only in a course. |
| p03 | en | bootcamp | frontend | cv_and_rich_github | 3 | Career changer from a web bootcamp; React/TypeScript strongly shown in repos, CSS and HTML in repos and CV. |
| p04 | en | l2 | general_programming | cv_only | 0 | Second-year beginner, no GitHub: everything is a claim or course context; one "want to learn". |
| p05 | en | recent_graduate | backend | cv_only | 0 | Recent graduate with a year of Java/Spring work at a company; no public code; experience must carry it. |
| p06 | en | master | machine_learning | cv_and_some_github | 3 | ML master's student whose GitHub is mostly forks; the one owned repo is small and mostly notebooks; PyTorch shown on the CV. |
| p07 | en | bachelor | devops | cv_and_some_github | 1 | DevOps-leaning student with an AWS certificate and an infra repo (Terraform/HCL); Kubernetes only claimed. |
| p08 | en | l3 | mobile | cv_and_some_github | 1 | Mobile student: Flutter/Dart shown in a repo; Kotlin only from a course; Firebase in project text. |
| p09 | en | l3 | cybersecurity | cv_and_some_github | 1 | Security student with vague mentions ("familiar with", "exposure to"), CTF work, and a small Python tools repo. |
| p10 | en | bachelor | embedded | cv_and_some_github | 1 | Embedded systems student: C/C++ on microcontrollers; an old repo for the robot project. |
| p11 | en | recent_graduate | testing | cv_and_some_github | 1 | QA-focused graduate: test automation in an internship and a Cypress repo; Selenium and Postman only listed. |
| p12 | fr | bachelor | web_backend_php | cv_and_some_github | 1 | Licence pro web: PHP/Laravel in a stage and a repo; MySQL; JavaScript only listed. |
| p13 | fr | master | data_engineering | cv_only | 0 | Master data engineering, no GitHub: stage with concrete Spark/Airflow work; Scala only listed. |
| p14 | fr | bts | it_support_networks | cv_only | 0 | BTS SIO (SISR): networks and support, concrete Windows Server/Cisco work in an alternance; "notions de Python". |
| p15 | fr | master | full_stack_js | cv_and_rich_github | 4 | Engineering school student, full-stack JavaScript with rich repos (Node/Express, Vue.js, MongoDB); a fork too. |
| p16 | fr | l3 | game_development | cv_and_some_github | 1 | Game dev student: Unity/C# game jam repo; Blender only listed; C++ only from a course. |
| p17 | fr | recent_graduate | backend_java | cv_and_some_github | 1 | Recent graduate, Java/Spring; repo where Java is under 10 % (mostly HTML templates), so the language share fails. |

## Adding or changing a profile

- Edit the JSON by hand. If you change a repo's `languages`, recompute `language_shares` (`app.ingestion.github_repos.language_shares`); the test will tell you if they don't match.
- Change a profile **before** its labels are written (M1.6), or update its labels in the same commit.
- Run `cd backend && uv run pytest tests/eval`.

## Real profiles (never committed)

Real, consented profiles (`docs/research/consent.md`) have the same format, but their GitHub part is a real import. They live in the team's private shared folder (ask Rasen for the link). Copy them into `backend/eval/data/private/profiles/`, which git ignores (D-013; a test checks this). Load them with `load_profiles(PRIVATE_PROFILES_DIR)`. Remove names, emails, phone numbers, addresses and profile links from the CV text before saving it there. Results from real profiles are reported separately, and only as scores.
