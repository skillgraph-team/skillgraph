# Glossary

Plain-language meanings of the terms used in this repo. Add a term whenever someone has to ask what it means.

## Working on the project
- **Milestone**: a stage of the project with a demo at the end (M0–M18).
- **Slice**: one small piece of work: one issue, one branch, one pull request. Named like `M3.5`.
- **Board**: the GitHub Project showing every slice and its status (Todo, In Progress, Done).
- **Branch**: a separate line of changes, so your work doesn't affect `main` until it's reviewed.
- **Pull request (PR)**: a request to merge a branch into `main`. It's where review happens.
- **Contract**: something everyone else builds on (evidence model, database schema, message format, API). Changing it after it's agreed needs the owner's approval.
- **CI (continuous integration)**: GitHub automatically running the checks (tests, lint, types) on every pull request.
- **Ruleset**: a GitHub setting that protects `main`, e.g. "only via a reviewed pull request with green CI".
- **Spike**: a quick, throwaway experiment to answer a risky question before building on it.
- **Fixture**: fixed example data used by tests (a made-up CV, a saved GitHub response).
- **Lint / type check**: automatic checks for style mistakes and type errors, before the code even runs.

## SkillGraph ideas
- **Evidence**: something that supports a skill: a CV mention, a project description, a repo's languages or code, a certificate, an assessment. Every skill must point to its evidence.
- **Source**: where evidence came from (an uploaded CV, a GitHub account).
- **Status**: how well a skill is supported. *Claimed*: the person says so. *Demonstrated*: supported by work, shown in code or described in the CV (when only the student's own words support it, the student reads *Described by you* and a recruiter *Described by the candidate*, D-050, D-051). *Assessed*: confirmed by a person from a verified organization (D-040). *Unverified*: not enough evidence. Exact rules: `docs/design/evidence-model.md`.
- **Confidence**: how sure we are about a skill's status, on the scale defined in the evidence model.
- **Code evidence** (`repo_code`): the lines of a repository's code where a skill is used, with a link to them. It shows that the project uses the skill, not that the person understands it (D-048).
- **Authored**: whether the person has commits in a code file. `true`: they have, or they're the repo's only contributor. `false`: only others have. Unknown: GitHub links no commit to any account.
- **Team repo**: a repository the student adds by its name (`owner/repo`) because someone else owns it. Only the files they have commits in can support a skill; its language shares can't.
- **Code check** (`code_check`): how the CV and the code compare for one skill: backed by the code, only mentioned in the repos, only on the CV, only in the code, or not something code can show. Never a status or a score.
- **The student's own words** (`self_described`): the CV, and what the student typed in the app (a project, an experience, a skill added by hand) or wrote on their own website. Not code, an uploaded certificate, a self-test or a confirmation.
- **"Based only on what you describe"**: the label on a match when only the student's own words support the required skills it matches.
- **AI credit**: the AI tools named in the student's own commit messages (such as a `Co-Authored-By` line). Shown as information; it never changes a skill.
- **Taxonomy**: our list of skills, with their other names and which skill belongs under which.
- **Alias**: another name for the same skill ("Postgres" for PostgreSQL).
- **Ground truth / labels**: the correct answers for the test profiles, written by Claude Code from the evidence model (D-036). The rules and the agents are scored against them.
- **System A / B / C**: names in older results. A: the fixed rules, no AI. C: the several agents with an orchestrator, which SkillGraph uses. B, a single agent, was removed (D-041).
- **Held-out set**: test examples written by someone who hasn't seen the code being tested, and run once.

## AI and agents
- **LLM**: large language model, the AI that reads and writes text.
- **Prompt**: the instructions given to an LLM.
- **Golden example**: an input with the exact answer we want; used to write prompts and as a test.
- **Structured output**: making the LLM answer in a fixed JSON shape that code can check.
- **Agent**: an LLM with instructions, the data it needs, and an expected answer shape, doing one job.
- **Agent loop**: ask the LLM → check its answer → if it cites something it wasn't given, say so and ask again → repeat until an answer is accepted or the step limit is hit.
- **Orchestrator**: the component that splits a request into tasks, gives them to agents in order, passes results along, handles failures and combines the results.
- **State machine**: a fixed set of states and allowed moves between them (a task can go from running to succeeded, never from succeeded back to running).
- **Record / replay, cassette**: saving real LLM answers to files (cassettes) and replaying them in tests, so tests are free, fast and give the same result every time.
- **Rate limit**: a cap on how many requests a service accepts per minute or day. Free LLM tiers and GitHub have them.
- **Retry with backoff**: trying again after a failure, waiting longer each time, a limited number of times.
- **Fault injection**: deliberately making things fail in tests to check the system handles it.
- **Token**: the unit LLMs count text in; it drives cost and limits. (Also, in auth, a login token: see below.)

## Backend and data
- **Endpoint**: one URL the backend responds to, like `GET /skills`.
- **API**: the set of all endpoints the frontend can call.
- **OpenAPI**: a file (`openapi.json`) describing every endpoint, from which frontend types can be generated.
- **Schema**: the database's tables, columns and links between them.
- **ORM**: a library (SQLAlchemy) that lets code work with tables as Python classes.
- **Migration**: a versioned script that changes the database structure, so everyone's database matches.
- **Cascade delete**: deleting a row also deletes the rows that belong to it (deleting a user deletes their evidence).
- **Authentication**: checking who a user is (login).
- **Password hashing**: storing a scrambled form of a password that can be checked but not reversed.
- **Login token / session cookie**: what the browser sends with each request to prove the user is logged in.

## Languages
- **Localization (i18n)**: making the app work in several languages. "i18n" is short for "internationalization" (18 letters between the i and the n).
- **Locale**: a language code the app uses: `en`, `fr` or `ar`.
- **RTL (right-to-left)**: text and layout that run from right to left, as in Arabic. The whole page mirrors: the menu moves to the right, arrows flip.
- **Translation key**: a name for a piece of interface text (`skills.status.demonstrated`) whose words live in `en.json`, `fr.json` and `ar.json`. The code uses the key, never the words.
- **Fallback language**: the language shown when a translation is missing (English).
- **CSS logical properties**: layout rules that follow the reading direction (`margin-inline-start` means "left" in English and "right" in Arabic), so one stylesheet works both ways.
- **Text normalization**: making different spellings of the same word comparable before matching: lowercase, French accents removed (`données` → `donnees`), Arabic letter variants and diacritics unified.
- **Term list**: the agreed translation of each SkillGraph concept in all three languages (`docs/design/localization.md`).

## Beyond the MVP
- **Assessment**: a timed quiz or a practical task. Taken alone it's practice (a **self-test**): a pass makes a skill at least `claimed`. Only a person from a verified organization can confirm a skill as `assessed` (D-040).
- **Practical task**: a small programming exercise with automated tests; the student's solution passes when all tests pass.
- **Sandbox**: an isolated place to run code someone else wrote, so it can't reach our secrets, our database or other users.
- **Template repository**: a GitHub repo students copy to start a practical task; GitHub Actions can run its tests on GitHub's machines.
- **GitHub Actions**: GitHub's service that runs commands (like tests) automatically when code is pushed.
- **SSRF (server-side request forgery)**: tricking our server into fetching an address it shouldn't, like `localhost` or a private network. Any feature that fetches a URL a user gave us must block this.
- **robots.txt**: a file where a website says which pages automated tools may read. We respect it.
- **Role**: what an account is allowed to do (student, organization member, organization admin, platform admin).
- **Moderation**: a person checking content (here, employer postings) before it goes public.
- **Audit log**: a permanent record of sensitive actions, such as who viewed which profile and when.
- **Minimum group size**: the smallest group for which an aggregate figure is shown; smaller groups are hidden so no one can be singled out.
- **Transactional email**: an email sent because of something a user did (password reset, notification), not marketing.
- **Accessibility**: making the app usable by everyone, including with a keyboard only, a screen reader, or low vision.

## Evaluation
- **Precision**: of the skills the system found, the share that were correct.
- **Recall**: of the correct skills, the share the system found.
- **F1**: one number combining precision and recall.
- **Precision@k**: of the top k recommended postings, the share that were labeled relevant.
- **Coordination overhead**: the extra time and cost of having several agents talk to each other instead of one.
- **Property-based test**: a test that checks a rule on many generated inputs ("more evidence never lowers confidence"), not just a few hand-picked ones.
