# Skill list (taxonomy)

The skills SkillGraph knows about, their other names, and which skill belongs under which.
CSV files (UTF-8, comma-separated, with a header row). The first three are loaded into
the `skills`, `skill_aliases` and `skill_relations` tables with
`cd backend && uv run python -m app.skills.taxonomy` (M4.2); run it again after editing
them. The others are read straight from here. The checks are in
`backend/tests/skills/test_skill_data.py`, `test_resource_data.py` and
`test_repo_mapping_data.py`.

## The files

**`skills.csv`**: `id,name_en,name_fr,name_ar,category`
- `id`: lowercase, readable and permanent: `postgresql`, `node.js`, `c++`, `c#`.
  Letters, digits and `. + # _ -` only, and it starts with a letter or digit (the
  database refuses anything else). Use `-` between words: `spring-boot`.
  **Never rename an id** once it's used. Profiles and postings point at it.
- `name_en`, `name_fr`, `name_ar`: the name shown to users in each interface language.
  All three are required. Technical names stay in Latin letters and are the same in all
  three (`Python`, `Docker`, `PostgreSQL`, `CI/CD`); general skills are translated
  (`Databases` / `Bases de données` / `قواعد البيانات`). Use the words from the term list
  in `docs/design/localization.md`. Arabic: Modern Standard Arabic, no diacritics. A
  technical term inside an Arabic name stays Latin: `تطوير Android`.
- `category`: one of the values below.

**`aliases.csv`**: `alias,skill_id`
- Other ways people write the skill, in English or French: `postgres,postgresql`,
  `js,javascript`, `base de données,databases`, `dev web,web-development`.
- No Arabic aliases: CVs and postings are read in English and French only (D-030).
  Arabic names are for display.
- Lowercase, keeping accents (`développement web`). Matching later removes case,
  punctuation and accent differences, so you don't need `Postgres` *and* `postgres`.
- Don't repeat the skill's own id or any of its three names; those are matched anyway.
  Don't add an unaccented copy either (`developpement web`): matching removes accents.
- Each alias belongs to **one** skill, and can't be another skill's name. If a word
  could mean two skills, leave it out.

**`relations.csv`**: `child_id,parent_id`
- "child belongs under parent": `postgresql,sql`, then `sql,databases`. A skill can have
  several parents (`r` is under both `programming` and `data-analysis`). Only link to
  the nearest parent: `postgresql → databases` is already implied by the chain.
- No loops (a skill can't end up under itself).

**`resources.csv`**: `skill_id,title,url,type,free,language`
- Free learning resources per skill. **This is the only place recommendations may take
  links from** (M4.8). An agent never makes up a link.
- `type`: `course`, `docs`, `tutorial` or `project_idea`. `free`: `yes` or `no`
  ("free to audit", like most edX and Coursera courses, counts as `yes`).
  `language`: the language the resource is written in (`en`, `fr`, `ar`), not the
  language it teaches.
- `title`: the resource's own name, in its own language.
- Every skill needs at least **2** free resources (the test checks this). Prefer
  official documentation and well-known free courses. Add French ones where they exist.
- `https://` links only. The same link may serve several skills (one row each).
- **Open every new link in a browser before adding it.** Prefer a stable address
  (`/stable/`, `/latest/`, no `?view=` version) over one that redirects to a version.

**`roles.csv`**: `id,name_en,name_fr,name_ar` and **`role_skills.csv`**: `role_id,skill_id,importance` (M21.1)
- The entry-level roles a profile is compared with, and the skills each asks for
  (`required` or `nice_to_have`), read straight from here by `app/skills/roles.py`.
- Ask for the broad skill when any tool will do (`databases`, not `postgresql`): a narrower
  skill covers it through `relations.csv`. Name a tool only when the role needs that one.
- A role's **first** skill is its core: a profile without it isn't shown the role.
- 3 or 4 required skills per role, what a junior posting would really insist on.

**`packages.csv`**: `package,skill_id` (M4.3)
- Package names from dependency files (`requirements.txt`, `pyproject.toml`,
  `package.json`, `pom.xml`) that are **not** already a skill's name or alias:
  `psycopg2,postgresql`, `react-dom,react`, `@angular/*,angular`.
- Lowercase. A trailing `*` matches any ending (`spring-boot-starter*`); the longest
  match wins. Scoped npm names (`@types/node`) only match through this file.
- Only list packages that clearly mean the skill. A helper library that works with many
  tools (`requests`, `lodash`) isn't a skill.

**`imports.csv`**: `family,import,skill_ids,names` (M18.3)
- What source code imports, for `repo_code` evidence. `family` is the import style:
  `python`, `javascript` (TypeScript too), `java` (Kotlin too), `php`, `csharp`, `dart`,
  `go`, `swift`, `ruby`. `import` is written as in the code (`sklearn`,
  `org.springframework`, `Doctrine\ORM`); it also covers everything under it, and the
  longest entry wins. JavaScript also uses `packages.csv`.
- `skill_ids`: one or more, separated by spaces, only skills the import clearly shows.
- `names`: for imports that don't say what they bring in (all of C#, Dart, Swift and Ruby;
  Java's `import x.*`): the names whose presence in the code is a use.
- Nothing is guessed: an import that isn't listed gives no skill. Leave out names that
  are also ordinary words or likely names for a student's own file (`motor`, `kafka`:
  list `kafka.KafkaProducer` instead).

- When a framework's own package is about another tool, list both: `org.springframework.kafka`
  is `spring kafka`.

**`templates.txt`**: starter files that project tools write (M18.6)
- One section per file: `=== name1 name2` (a leading `*` matches any beginning; a name with a
  `/` is the end of the path, `templates/service.yaml`), then the file's lines, pasted as the tool writes them. The lines of other versions go in the same
  section, in any order. Leave out imports, comments and lines that are only strings.
- `__NAME__` stands for any name (a Java class called after the project).
- A student's file is "untouched" only when **every** line of its code is listed, so a
  missing line is harmless and a line that students write themselves is not: never add one.

**`shown_words.txt`**: the only words shown when they stand as a value in code or settings (M18.3)
- `image: postgres` stays, `password: sunshine` becomes `password: …` (app/skills/code_shown.py).
- Add names of technologies and their own keywords only; never a word that could be a password,
  a person or a place. A missing word only hides a little more.

**`github_languages.csv`**: `language,skill_id` (M4.3)
- GitHub language names that aren't a skill's name or alias: `Dockerfile,docker`,
  `HCL,terraform`. Written exactly as GitHub writes them.

## Categories

| category | for | examples |
|---|---|---|
| `area` | a broad field that groups other skills | `databases`, `web-development` |
| `language` | a programming or markup language | `python`, `sql`, `html` |
| `framework` | a framework or platform you build on | `react`, `django`, `android` |
| `library` | a library used inside code | `pandas`, `pytorch` |
| `database` | a database engine | `postgresql`, `mongodb` |
| `cloud` | a cloud provider or hosted service | `aws`, `firebase` |
| `devops` | build, deploy and run tools | `docker`, `kubernetes` |
| `tool` | other software people use | `git`, `figma`, `excel` |
| `data` | data and analytics skills and tools | `statistics`, `apache-spark` |
| `ai` | AI and machine learning topics | `deep-learning`, `nlp` |
| `practice` | a method or way of working | `rest-api`, `agile`, `unit-testing` |
| `soft` | soft skills | `teamwork`, `communication` |
| `spoken_language` | human languages | `english`, `french` |

A new category also needs to be added to `CATEGORIES` in the test file.

## How to add a skill

1. Check it isn't already there under another name: search `skills.csv` *and*
   `aliases.csv`.
2. Add a row to `skills.csv`: id, the three names, category.
3. Add its other names to `aliases.csv` (English and French spellings, short forms).
4. Add one row per parent to `relations.csv`.
5. Add at least 2 free resources to `resources.csv`.
6. Run `cd backend && uv run pytest tests/skills`. It reports duplicates, bad ids, aliases
   pointing nowhere and loops.

Keep the list between 400 and 600 skills (the test checks this; D-054). It covers what a
computer science student learns or an internship asks for, not every technology there is:
the AI agents are sent the whole list with each CV and posting, so each skill costs a little.

**Only add skills companies ask for** (Rasen, M22.2). Search current job ads: at least 3
different ones must ask for it, and the count goes in **`demand.csv`**
(`skill_id,job_ads,in_demand_list`; `yes` when it's on O*NET's in-demand list). Read the ads:
"no LeetCode" and "Data Privacy Notice" are not requests.

**To take a skill off the list**, delete its rows in the other files and add it to
**`retired_skills.csv`**. Databases that have it keep it for existing profiles and postings, but
it is no longer recognised. Without that row, loading stops when the skill is in use.

**Before adding a name, ask what else it could mean** (`test_wide_skill_list.py`):
- A person's name, a company form or a job title (`Julia`, `SAS`, `Chef`) goes in only inside a
  longer name (`Julia language`, `SAS software`, `Chef Infra`).
- An ordinary word (`vite`, `eclipse`) also goes in `AMBIGUOUS` (`app/skills/index.py`).
- A product is never an alias of a competitor: Zabbix isn't evidence of Nagios.
- The longest name wins, so `kafka streams` as an alias of stream processing would hide Kafka.
