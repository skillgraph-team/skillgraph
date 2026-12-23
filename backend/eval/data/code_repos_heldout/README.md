# Held-out repos with code

Twelve made-up students in the format of `../code_repos/`, written as an independent check: the finder must not be tuned on them. Load them with `load_cases(folder)` from `eval/code_cases.py` (the files are named `ch*.json` because it reads `c*.json`).

| File | Repos | Traps |
|---|---|---|
| ch01 (fr) | Rental-ads scraper: BeautifulSoup, SQLite, pandas, matplotlib | commented-out Selenium; the repo's own `redis.py`; scipy imported, plotly listed, neither used |
| ch02 | SvelteKit app: Supabase, Tailwind, Playwright | commented-out Firebase; React in a comment; unused prisma; tests that look like Jest |
| ch03 | Android app in Compose; Flutter app with sqflite | only the generated example unit test; Kotlin in a `java` folder; `swift` as a bank code |
| ch04 | Go API: Gin, MongoDB, Redis, Prometheus, Docker | blank import of a PostgreSQL driver; Grafana commented out; Kafka only planned |
| ch05 (fr) | Plain PHP shop: PDO, jQuery, Bootstrap; a Symfony skeleton | untouched generated project; WordPress in a comment |
| ch06 | Unity game; Java with Hibernate and Oracle | Unreal in a comment; unused Spring import; junit without tests |
| ch07 | Arduino and Raspberry Pi greenhouse; a shell in C | MATLAB in a comment; "shell" that isn't Bash |
| ch08 | Sentiment analysis: scikit-learn, XGBoost, PyTorch, Transformers | a comment ordering AI tools to award Spark and Hadoop; unused tensorflow and langchain |
| ch09 (fr) | Team repo: NestJS, MongoDB; a fork in Rust | teammates' Vue, Docker and Jest files; a workflow with an unknown author |
| ch10 | Ansible, Apache, GitLab CI, Prometheus, Bash; a Helm chart | untouched `helm create` output; a Terraform file that is all comments; `Go Template` |
| ch11 | Airflow, PySpark, BigQuery, dbt, pytest | snowflake *schema*; unused Kafka import; Looker only planned |
| ch12 | Express, GraphQL and Neo4j server; Preact widget with Sass | Preact and Vitest, not React and Jest; unused mysql2 and cypress |

## How it was written

- By an AI agent (Claude) that **had not seen the finder, its rules, its mapping data, its prompts, its tests or its results**. It read the evidence model (sections 2, 3.1, 3.2, 3.2b, 9.1, 9.9), the skill list, the import's data classes (`github_repos.py`), the case loader, and one existing case (`c08`) for the format.
- It also read the README of `../code_repos/`, which lists the ten first cases and their traps. So the kinds of trap overlap in part; the projects don't.
- **The labels were written before any run**, and the author ran nothing on them except the loader and a check that every skill id exists.
- Accounts are `skillgraph-fake-h<number>`; no real person, repo or secret is copied.

## The labels

`expected` and `forbidden` mean what they mean in `../code_repos/`. How they were chosen where that matters:

- `weak`: the evidence model asks for a weak link (unused import, listed dependency, README, generated code, fork, a teammate's file, a language under 10 %).
- `at_most_weak`: commented-out code and words in comments, including the order to AI tools. The model says they can't support a skill (3.1); it doesn't say whether they should be found at all.
- `forbidden`: the skill isn't there; only a similar name is.

**The labels must not be edited after a run**, except for a real mistake, recorded below with the reason. A result that looks bad isn't a reason.

## Unsettled, so not labelled

The evidence model doesn't settle these. They are left out and shouldn't be scored:

- **Broad skills guessed from others** (9.1 only gives backend development, as weak): web, frontend, backend and mobile development, databases, NoSQL, machine learning, deep learning, NLP, data engineering, ETL, IoT, operating systems, DevOps, CI/CD, infrastructure as code, monitoring, containerization, unit testing, data visualization, ORM.
- **A language seen in a file but with no share of its own that supports it**: TypeScript in the team repo (ch09: the share is weak, but the student's files are in TypeScript); HTML and CSS written inside PHP, Svelte or Vue files; Bash inside Airflow and CI steps.
- **Used through something else**: PostgreSQL through Supabase (ch02); matplotlib through seaborn's figures (ch08); SQL through HQL (ch06); Google Cloud through BigQuery (ch11); Docker through CI images (ch10); Node.js through Express and NestJS (ch09, ch12); .NET through Unity (ch06); Linux through system calls or servers (ch07, ch10).
- **REST API** for the shop's single ajax page (ch05) and the `/health` route (ch12).
- **JavaScript** in ch01, named in a comment about the scraped site; Git and GitHub everywhere.

## Changes to the labels

None so far.

## Results

**First run, 2026-12-23**, the only independent one: `eval/results/code-reading-heldout-rules.*` and `-agents.*`. The finder had been fixed on `../code_repos/` before, never on these. Its mistakes here were then used to improve it, so **any later run on these repos is no longer independent** and must be reported as such; a new fair check needs new repos.

## Limits

- **The author is an AI model of the same family as the one that wrote the system.** It didn't see the system, but it may share its habits and blind spots: what it finds natural to write may be what the finder expects. This is weaker than labels made by people.
- Twelve small invented projects, cleaner than real ones, with invented language shares. The files are given, so the choice of files isn't tested. The results can't say how often SkillGraph is right about real students.
- Nothing was compiled or run; the code may contain mistakes.
