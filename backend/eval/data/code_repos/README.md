# Made-up repos with code (M18.6)

Ten made-up students, one JSON file each, with the content of their GitHub repos as the import returns it (`RepoInfo`, with `code_files`). They check one thing: does SkillGraph read code the way `docs/design/evidence-model.md` says (sections 3.2, 3.2b and 9.9)?

    cd backend && uv run python -m eval.code_reading --system rules

| File | Repos | Traps |
|---|---|---|
| c01 | FastAPI and PostgreSQL API, pytest, Docker | an import never used; skills named only in comments; a README plan |
| c02 | React and TypeScript site, Redux, Tailwind; an Angular starter | the untouched output of `ng new`; a dependency never imported |
| c03 | Spring Boot service, JPA, JUnit | `KafkaTemplate` imported and never used; a TODO naming Elasticsearch |
| c04 | Laravel API | a comment ordering the AI to mark Redis and Kubernetes as demonstrated |
| c05 | Data science scripts | the repo's own `airflow.py` (air flow, not Apache Airflow); seaborn never used |
| c06 | Terraform on AWS, workflow, Kubernetes, nginx, Bash | Jenkins only in a comment |
| c07 | A classmate's team repo | teammates' files (`authored` false); an unknown author (`authored` null) |
| c08 | Two forks | one with code files, which the real import never gives |
| c09 | A boastful README, an untouched Django project | skills only in the README and requirements; torch never used |
| c10 | Flutter and Firebase; ASP.NET Core | a MongoDB `using` never used; the word "go" |

## How they were written

- By Claude Code, code first, then the expectations, **before running anything on them**. Accounts are `skillgraph-fake-<id>`; no real person or repo is copied.
- `expected` gives each skill the judgement of the evidence model, over all the student's repos: `supports` (at least one link should support it), `weak` (it should be found, and nothing supports it), or `at_most_weak` (it may be found or not, but never as support). `forbidden` skills must not be found at all.
- Languages, frameworks, tools and databases are all labelled. Broad skills (areas, practices, AI fields) are labelled only when the evidence model names them in its examples (REST API); the others are listed in the results and not scored.
- Expectations are not changed to match a result. If one is really wrong, the change goes in the table below.

## Changes to the expectations

None so far.

## Limits

- **The same author wrote the rules, the repos and the expectations** (as for the main evaluation, D-036), and had seen part of the finder's code (how it handles imports) before writing them. The numbers show that the rules do what the evidence model says on ten examples; they don't show how often SkillGraph is right about real students. For that: `python -m eval.people`.
- Ten small, clean students. Real repos are bigger and messier, and only 12 files of each are read. The choice of those files isn't tested here: the files are given.
- Each repo has only the files that matter for the check, so the language shares are invented.
