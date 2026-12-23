# Evidence model

**Contract** (D-006; extended by D-033, D-040, D-043, D-048, D-049, D-050, D-051). **Owner: Rasen.** Changing anything here needs a new D-entry approved by the owner.
Used by: database schema (M2.4), hand labels (M1.6), skill finders (M4.2, M4.3), status rules (M4.4), Evidence Evaluation Agent (M6.3), matching, and the UI.

This page defines what counts as evidence, how a skill's **status** and **confidence** follow from its evidence, and gives worked examples. If code, labels or prompts disagree with this page, this page wins and the other thing is a bug.

---

## 1. The pieces

| Term | What it is |
|---|---|
| **Source** | One thing we read: an uploaded CV, one GitHub repo, a certificate, a project the user typed in, a portfolio website, a LinkedIn PDF export (D-043). Has a `source_id`. |
| **Evidence record** | One exact piece of a source that mentions or shows a skill: the quote, where it is, its type and its language (section 6). |
| **Evidence link** | Connects one skill to one evidence record, with a **judgement**: `supports` or `weak` (section 3). One evidence record can be linked to several skills ("built a REST API with FastAPI and PostgreSQL" → three skills). |
| **Skill record** | A skill on a person's profile, with its links, its status and its confidence. **No skill record without at least one link** ("no skill without a source"). |

The flow is always the same, for the rules and the multi-agent system:

1. Finders (or an agent) create evidence records and link them to skills.
2. Rules (System A), or rules and an agent (System C, section 3.5), mark each link `supports` or `weak`.
3. **Fixed rules** (section 4 and 5) turn the links into status and confidence. No system picks the status freely; the systems only differ in how well they do step 2.

---

## 2. Evidence types

A fixed list. Every evidence record has exactly one type. The **level** column says the most a supporting link of that type can do for a status.

| Type | What it is | Level when `supports` | Points to |
|---|---|---|---|
| `cv_skills_list` | The skill is named in the CV's skills / technologies list | claim | CV section, page |
| `cv_summary` | The skill is named in the CV's profile / summary / objective | claim | CV section, page |
| `cv_experience` | A job, internship or volunteering entry describes using the skill | work | CV section, page |
| `cv_project` | A project entry on the CV describes using the skill | work | CV section, page |
| `cv_education` | A degree, course or module name mentions the skill | context only (never raises status) | CV section, page |
| `certificate` | A course certificate or certification naming the skill | claim | certificate source, or CV section |
| `repo_language` | GitHub's language share for a repo | work, only if the conditions in 3.2 hold | repo, language, share |
| `repo_dependency` | A package in a dependency file (`requirements.txt`, `pyproject.toml`, `package.json`, …) | context only (never raises status) | repo, file path, line |
| `repo_code` | Code in the repo that actually uses the skill (routes, queries, tests, config) | work | repo, file path, lines |
| `repo_readme` | The repo's README mentions the skill | context only (never raises status) | repo, file path, lines |
| `manual_project` | A project the user described in the app (not on the CV) | work | manual project id |
| `portfolio_project` | A project on the person's portfolio website describes using the skill (D-043) | work | portfolio source, page URL, heading |
| `user_added` | The user added the skill by hand (section 8) | claim | — (the user's action) |
| `self_test` | Result of a SkillGraph assessment the student took alone, as practice: a quiz or a practical task (`docs/design/assessments.md`, D-040). One record per finished attempt. | claim | the assessment taken (a `self_test` source, one per user per assessment) and the attempt id |
| `assessment` | A person from a verified organization confirmed the skill using a SkillGraph assessment (D-040, M11.12). | assessment | the confirmation (who, which organization, which assessment, when) |

Groups used by the rules:
- **Work types:** `cv_experience`, `cv_project`, `repo_language`, `repo_code`, `manual_project`, `portfolio_project`
- **Claim types:** `cv_skills_list`, `cv_summary`, `certificate`, `user_added`, `self_test`
- **Context types:** `cv_education`, `repo_dependency`, `repo_readme`. They are stored because they help explain a skill and point to where to look, but they never raise a status or confidence. Their links are always `weak`. A validator rejects `supports` on them.
- **Assessment type:** `assessment`

Why a certificate is only a claim: finishing a course isn't doing the work. It still raises confidence (section 5), more so when its link is checked (section 2.1).

**A LinkedIn PDF export (D-043)** is a source of kind `linkedin_pdf` that reuses the CV types: Skills → `cv_skills_list`, About → `cv_summary`, Experience → `cv_experience`, Projects → `cv_project`, Education → `cv_education`, Licenses & certifications → `certificate`. Its location is the section and page, as for a CV.

### 2.1 Certificate links (D-043)

A certificate may carry a credential link or id. M12.3 checks it and stores the result on the certificate source; the finder copies it into each certificate evidence's location as `link_status` (like `is_fork` for repos):

| `link_status` | Meaning | Effect on the link |
|---|---|---|
| `none` | No link or id given | As before: `certificate_match` / `certificate_loose` |
| `unchecked` | Given, not checked yet, or the issuer's site didn't answer | As `none` |
| `checked` | The issuer's page exists and matches the person's name and the certificate's title | If it supports: reason `certificate_link_checked`, and it **counts twice** for confidence (section 5) |
| `mismatch` | The page exists but the name or title differs | Always `weak`, reason `certificate_link_mismatch` |

The status never changes: a checked certificate is still a claim. `checked` and `mismatch` are facts from the check, not readings, so they are set by the rules, never by an agent.

---

## 3. Judging one link: `supports` or `weak`

This is the only judgement a rule or an agent makes. Judge **this one piece of evidence** for **this one skill**. Don't look at the person's other evidence.

### 3.1 General test
- **`supports`**: the evidence states the skill directly (claim types) or shows the person doing concrete work with it (work types).
- **`weak`**: it only hints at the skill, mentions it in passing, or the skill has to be guessed from something else.

### 3.2 Per type

| Type | `supports` when… | `weak` when… |
|---|---|---|
| `cv_skills_list`, `cv_summary` | The skill is named as something the person has, at any level ("Python", "notions de Docker"). | The person only says they want to learn it ("interested in Kubernetes"), or the skill is only guessed from another one. |
| `cv_experience`, `cv_project` | The text names the skill **used in concrete work**: what was built or done with it. "Built a REST API with FastAPI", "Développement d'un tableau de bord en React". | Vague or passive: "familiar with Docker", "exposure to Agile", a bare "Technologies: …" line without saying what was done. **A weak link here still makes the skill claimed** (section 4), because the person says it. |
| `certificate` | The certificate names the skill or is clearly about it (`certificate_link_checked` when its link is checked, section 2.1). | Only loosely related ("Digital skills fundamentals" for SQL), or its link is a `mismatch` (`certificate_link_mismatch`). |
| `repo_language` | **All three hold:** the language is **≥ 10 %** of the repo's code (GitHub's byte share); the repo is **owned by the person's GitHub account**; the repo **is not a fork**. | Any of the three fails, or only other people wrote the language (`not_author`, section 3.2b). |
| `repo_code` | The code really uses the skill (defines routes, runs queries, configures the tool, has tests for it), the repo **is not a fork**, and **the person wrote in that file** (section 3.2b). | Generated or template code only, a one-line import, a fork, or a file the person has no commits in. |
| `manual_project`, `portfolio_project` | Same test as `cv_project`. | Same as `cv_project`. |
| `user_added` | Always `supports` (it's the person's own claim). | — |
| `cv_education`, `repo_dependency`, `repo_readme` | Never. | Always. |
| `self_test` | The person passed the self-test (`self_test_passed`). Set from the result alone, never by an agent. | Not passed (`self_test_not_passed`) or not finished in time (`self_test_incomplete`). |
| `assessment` | A person confirmed the skill (`assessment_confirmed`, M11.12). Never set by an agent. | — |

"Owned by the person's GitHub account" means the repo's owner is the GitHub username the person gave us. In the MVP this doesn't prove the account is theirs (see D-009).

### 3.2b Who wrote the code (D-048)

Each `repo_code` record's location has `owned`, `is_fork` and `authored`:

| `authored` | Meaning |
|---|---|
| `true` | The person is the repo's only contributor (every commit is linked to their account), or has at least one commit in this file |
| `false` | Others contribute to the repo and the person has no linked commit in this file. Commits linked to no account count as someone else's: they may be a teammate's |
| `null` | GitHub can't say (no commits linked to any account) |

A `repo_code` link can support only if `is_fork` is false **and** (`authored` is true, **or** `authored` is null and `owned` is true). Otherwise it's weak: `forked_repo`, then `not_author` (`authored` is false), then `not_owned_repo`. These are facts, so the validator enforces them on the agents too. Then comes the use: real (`code_uses_skill`) or not (`template_or_trivial_code`). The rules decide it when the facts are clear, and the agent reads the rest (section 3.5).

- **A language only teammates wrote.** GitHub's share counts everyone's code. In the person's own repo, when code files of the language were read and `authored` is false for all of them, the `repo_language` link is weak (`not_author`) and its location has `authored: false`. When it isn't sure, nothing changes: commits linked to no account (they may be the person's own), no file of that language was read, one has `authored` true or null, or the repo has files of that language (or a notebook, which can hold any) that were not read or not checked. The import records those languages in `unread_languages`; an older import doesn't have it, so its languages stay as they were until it's imported again.
- A **team repo** is one the person adds by name and has commits in, owned by someone else. Its `repo_language` links stay weak (`not_owned_repo`): the share is the whole team's.
- **AI tools credited in commit messages** are stored on the repo source and shown to the person. They never change a judgement: code shows that a project uses a skill, not that the person understands it.

### 3.3 Inferred skills
A skill that doesn't appear anywhere, but follows from others ("Python + REST API + PostgreSQL" → "backend development"), is linked to the **same evidence records** as the skills it comes from, every link `weak`, with reason code `inferred_from_related` and the ids of those skills. Result: always **unverified · low** unless direct evidence for it shows up. (An inferred link to a CV project never counts as a vague mention: the text doesn't name the skill.)

### 3.4 Reason codes
Each link carries a short reason code so the UI can explain it in the user's language (the backend never returns sentences). The starting list; M4.4 and M6.3 may add codes but must not reuse one for a different meaning:

`concrete_work`, `named_in_list`, `named_in_summary`, `vague_mention`, `wants_to_learn`, `certificate_match`, `certificate_loose`, `certificate_link_checked`, `certificate_link_mismatch` (D-043), `language_share_ok`, `language_share_low`, `not_owned_repo`, `forked_repo`, `not_author` (D-048), `code_uses_skill`, `template_or_trivial_code`, `dependency_only`, `readme_only`, `education_only`, `added_by_user`, `inferred_from_related`, `self_test_passed`, `self_test_not_passed`, `self_test_incomplete` (D-040), `assessment_confirmed` (M11.12). `assessment_passed` and `assessment_failed` were D-020's codes; nothing produces them since D-040.

### 3.5 Who judges in an agents' build (D-049)

A build by the rules judges everything with the rules. In a build by the agents, the rules still judge what is a fact, and the Evidence Agent judges what has to be read (`backend/app/skills/who_decides.py`):

| Evidence | Judged by |
|---|---|
| `cv_education`, `repo_dependency`, `repo_readme`, `repo_language`, `user_added`, `self_test`, `assessment` | The rules |
| `certificate` | The rules if its link is `checked` or a `mismatch`, else the agent |
| `cv_skills_list`, `cv_summary`, `cv_experience`, `cv_project`, `manual_project`, `portfolio_project` | The agent |
| `repo_code` that fails a fact: section 3.2b, `uses` is 0, fewer than 5 lines of code, `own_lines` is 0 | The rules: weak |
| `repo_code` that is **clear**: `uses` ≥ 2, `code_lines` ≥ 10 (`config_lines` for a configuration file), no `own_lines` | The rules: supports |
| Any other `repo_code`: **doubtful** | The agent |

A configuration file's `config_lines` are its lines without comments, blank lines and lone brackets. A short one is never refused for its size, because a real Dockerfile can have five lines; it is doubtful, so the agent reads it. In a build by the rules, doubtful code still supports. Evidence stored without `config_lines` counts as long enough, as before.

Pieces judged by the rules have a reason code and no explanation. Status and confidence are computed over all the links together.

---

## 4. Status rules

Statuses form a ladder: **unverified < claimed < demonstrated < assessed**. A skill gets the highest step its links reach:

```
assessed      if any link is type assessment            and supports
demonstrated  elif any link is a work type               and supports
claimed       elif any link is a claim type              and supports
              or   any link is cv_experience/cv_project  and weak      (a vague mention is still the person's claim)
                                                         and not inferred_from_related
unverified    otherwise   (only weak links, only inferred links, or no links at all)
```

- An **empty** list of links gives `unverified`. Skill records never have an empty list, but the same rules are used for job requirements, where "no evidence" is the normal case.
- **`assessed` comes only from a supporting `assessment` link**, which only a person's confirmation creates (D-040, `docs/design/assessments.md` §8). A self-test is a claim type. Agents never judge self-test or assessment links and never output `assessed` themselves. A self-test that isn't a pass is a `weak` link, so it never lowers a status.
- The rules are deterministic: the same links always give the same status. An agent that reports a status must report the one these rules give for its own judgements. If not, the validator rejects it.

---

## 5. Confidence rules

Three levels: **low < medium < high**. Shown as words (translation keys), stored as the codes `low` / `medium` / `high`, mapped to 1 / 2 / 3 for charts.

Count the person's **independent supporting links**: links marked `supports`, of a work, claim or assessment type, counted once per distinct **(source, type)** pair. Two links are independent if they come from different sources (the CV and a repo, two different repos) **or** have different types (the CV's skills list and a CV project).

| Count | Confidence |
|---|---|
| 0 | **low**: only weak or inferred evidence |
| 1 | **medium** |
| 2 or more | **high** |

- `unverified` is always **low** (it has 0 supporting links by definition).
- Weak links never add to confidence. So a skill claimed only through a vague CV project mention is **claimed · low**.
- Two `repo_code` links in the same repo count once. One CV project description alone is at most **medium**.
- A supporting `certificate` link with a checked link (`certificate_link_checked`) counts as **two** independent links: the certificate and the issuer's record (D-043). On its own it gives **high**.
- Adding a supporting link can only keep or raise the count, so **more supporting evidence never lowers confidence**. This is a property test in M4.4.

Confidence is about how well-backed the skill is overall, so links below the status's level still count: a skill demonstrated by a repo and also listed on the CV is high.

---

## 6. What an evidence record stores

| Field | Rule |
|---|---|
| `type` | One value from section 2. |
| `source_id` | The CV, repo, certificate or manual project it came from. |
| `quote` | The exact text, copied character for character, **at most ~300 characters** (cut at a word boundary and mark the cut with `…`). For `repo_language` there is no text: store e.g. `Python 90%`. **Never translated.** |
| `location` | Where to find it: CV section name and page; repo full name + file path + line range; dependency file + line; language + share for `repo_language`. |
| `language` | Detected language of the quote: `en`, `fr`, `ar` or `other`. Code and package names count as `other`. |

- The UI shows quotes exactly as stored, inside an element with `lang="<language>"` and `dir="auto"`, so Arabic quotes display right-to-left inside an English page and the other way round.
- Agents and explanations cite evidence by its id, never by retyping the quote.
- Deleting a user deletes their sources, evidence records and links.
- Exact column names and tables are M2.4's job; the fields above are what it must hold.

---

## 7. Guardrails (checked by a validator, M4.4 / M6.3)

1. No skill record without at least one link.
2. A link can only cite evidence records that were given to the agent for this person.
3. `supports` is rejected on a context type (`cv_education`, `repo_dependency`, `repo_readme`).
4. `supports` is rejected on a `repo_language` link that fails the conditions in 3.2, and on a `repo_code` link that fails those in 3.2b (the data to check is in `location`).
5. `demonstrated` is rejected unless at least one work-type link is `supports`. `assessed` is rejected unless the skill has a supporting `assessment` link (D-020).
6. The reported status and confidence must equal what sections 4 and 5 compute from the links.

---

## 8. User corrections

Users can **hide**, **dispute** or **add** a skill. They can never raise a status directly.

- **Hide:** the skill stays stored but isn't shown and isn't used in matching.
- **Dispute:** the skill is flagged `disputed`. Status and confidence stay as computed; the UI shows the flag.
- **Add:** creates a `user_added` evidence record and link (claim type, `supports`). So an added skill is at most **claimed** on its own; if other evidence already demonstrates it, nothing changes.

Building these features is a later slice; the model only needs the `user_added` type and the hidden / disputed flags.

**Typed profile entries (D-033).** A project the user types in is `manual_project` evidence (work type). A typed education entry is evidence only through a certificate linked to it (`certificate`, claim type); without one it isn't evidence. A typed experience entry counts exactly like a CV's experience section: type `cv_experience`, judged by the same test (concrete work → supports; vague → weak, still claimed). A certificate for it (an internship certificate) adds `certificate` evidence. Stored as a source of kind `manual_experience` pointing to its entry (`sources.experience_id`, M4.11); its evidence's location is `{"typed": true, "experience_id", "field": "role" | "description", "line"}`, and the skills screen labels it "Your experience".

---

## 9. Worked examples

Each table lists every link for the skill, its judgement, then the result. "CV" is one source; each repo is its own source.

### 9.1 Report §4.3: Python REST API with PostgreSQL

Repo `shop-api`, owned by the person, not a fork: 90 % Python; FastAPI route handlers in `app/routes.py`; `psycopg` in `requirements.txt`; SQL queries against a PostgreSQL database in `app/db.py`. The CV skills list says "Python, SQL".

| Skill | Links | Status · confidence | Why |
|---|---|---|---|
| Python | `repo_language` "Python 90%" supports · `repo_code` `app/routes.py` supports · `cv_skills_list` "Python" supports | **demonstrated · high** | Work-type support; 3 independent links. |
| SQL | `repo_code` `app/db.py` supports · `cv_skills_list` "SQL" supports | **demonstrated · high** | Work-type support; 2 independent links (repo + CV). |
| REST API development | `repo_code` `app/routes.py` supports · `repo_dependency` `fastapi` weak | **demonstrated · medium** | One supporting link; the dependency doesn't count. |
| PostgreSQL | `repo_code` `app/db.py` (connects with psycopg, PostgreSQL-specific SQL) supports · `repo_dependency` `psycopg` weak | **demonstrated · medium** | One supporting link. With only the dependency it would be unverified · low. |
| Backend development | all links weak, `inferred_from_related` (Python, REST API, PostgreSQL) | **unverified · low** | Inferred only. |

This is the point of report §4.3: the five skills come from the same repo but don't all get the same confidence.

### 9.2 French CV, no GitHub

Skills list: « Python, Django, Git ». Projects: « Développement d'une application de gestion de bibliothèque avec Django et PostgreSQL (authentification, recherche, API REST). » Education: « Licence Informatique – module Bases de données ».

| Skill | Links | Status · confidence |
|---|---|---|
| Django | `cv_project` supports (`concrete_work`) · `cv_skills_list` supports | **demonstrated · high** (same CV, but two different types) |
| PostgreSQL | `cv_project` supports | **demonstrated · medium** |
| REST API development | `cv_project` supports | **demonstrated · medium** |
| Python | `cv_skills_list` supports | **claimed · medium** (the project names Django, not Python; we don't infer it into a support) |
| Git | `cv_skills_list` supports | **claimed · medium** |
| Databases | `cv_education` weak (`education_only`) | **unverified · low** |

Quotes are stored in French with `language: fr`, even when the user reads the app in English or Arabic.

### 9.3 Arabic CV with a vague mention

Skills list: «المهارات: Python، تعلّم الآلة». Experience: «متدرّب في شركة ناشئة: اطّلعت على Docker». (Roughly: "Intern at a startup: got acquainted with Docker.")

| Skill | Links | Status · confidence |
|---|---|---|
| Python | `cv_skills_list` supports | **claimed · medium** |
| Machine learning | `cv_skills_list` supports | **claimed · medium** |
| Docker | `cv_experience` weak (`vague_mention`) | **claimed · low**: the person says it, but no concrete work |

Quotes are stored in Arabic with `language: ar` and shown with `dir="auto"`. (The Arabic sample text should be checked by a fluent member, as in M2.8.)

### 9.4 A forked repo

Repo `awesome-dashboard` is a **fork** of someone else's project: 80 % JavaScript, React components. Nothing on the CV mentions JavaScript or React.

| Skill | Links | Status · confidence |
|---|---|---|
| JavaScript | `repo_language` weak (`forked_repo`) | **unverified · low** |
| React | `repo_code` weak (`forked_repo`) | **unverified · low** |

If the CV listed "JavaScript", JavaScript would become **claimed · medium**: the fork still adds nothing.

### 9.5 Certificate plus skills list

Certificate "AWS Certified Cloud Practitioner"; the CV skills list says "AWS".

| Skill | Links | Status · confidence |
|---|---|---|
| AWS | `certificate` supports · `cv_skills_list` supports | **claimed · high**: claimed because neither is work; high because two independent links |

### 9.5b Checked certificate, and a mismatch (D-043)

Certificate "AWS Certified Cloud Practitioner" with a credential link the issuer's page confirms; nothing else about AWS. A second certificate, "Google Data Analytics", links to a page in someone else's name.

| Skill | Links | Status · confidence |
|---|---|---|
| AWS | `certificate` supports (`certificate_link_checked`) | **claimed · high**: still a claim; the certificate and the issuer's record count as two links |
| Data analysis | `certificate` weak (`certificate_link_mismatch`) | **unverified · low**: the only link is weak |

### 9.5c Portfolio and LinkedIn export (D-043)

Portfolio page "Projects": "Built a booking app with React and Firebase". LinkedIn export, Skills section: "React".

| Skill | Links | Status · confidence |
|---|---|---|
| React | `portfolio_project` supports (`concrete_work`) · `cv_skills_list` supports (from the `linkedin_pdf` source) | **demonstrated · high**: a work link; two independent links |
| Firebase | `portfolio_project` supports | **demonstrated · medium** |

### 9.6 A small language share

Repo `thesis-tools`, owned, not a fork: 94 % Python, 6 % Shell.

| Skill | Links | Status · confidence |
|---|---|---|
| Shell scripting | `repo_language` weak (`language_share_low`) | **unverified · low** |

If `scripts/build.sh` does real work, a `repo_code` link to it supports, giving **demonstrated · medium**.

### 9.7 User corrections

- The user adds "Figma" (no other evidence): `user_added` supports → **claimed · medium**.
- The user disputes "Machine learning" from 9.3: stays **claimed · medium**, flagged `disputed`.
- The user hides "Git": still stored as **claimed · medium**, not shown and not used in matching.

### 9.8 A job requirement with no evidence

A posting requires "Kubernetes"; the person has nothing linked to it. The rules on an empty list give **unverified · low**, which matching reports as a gap.

### 9.9 A team repo (D-048)

`team/shop` belongs to an organization and has four contributors. The person has commits in `api/routes.py` (FastAPI routes) and none in `web/App.tsx` (React components). The repo is 70 % Python. The CV lists "FastAPI, React".

| Skill | Links | Status · confidence |
|---|---|---|
| FastAPI | `repo_code` supports (`code_uses_skill`) · `cv_skills_list` supports | **demonstrated · high** |
| React | `repo_code` weak (`not_author`) · `cv_skills_list` supports | **claimed · medium** |
| Python | `repo_language` weak (`not_owned_repo`) | **unverified · low**, unless `api/routes.py` also gives a `repo_code` link for Python |

---

## 10. Using this page

- **Labelers (M1.6):** for each skill, list its evidence, judge each link with section 3, then read status and confidence off sections 4 and 5. Don't judge the status "by feel".
- **Rules (M4.4):** sections 3–5 are the specification. Every example in section 9 should become a test.
- **Agents (M6.3):** the agent's job is section 3 (and the reason codes), for the pieces section 3.5 gives it. Status and confidence are then computed or validated by section 7.
- **Schema (M2.4):** the allowed values for type, judgement, status, confidence and language are exactly the codes on this page.

---

## 11. The CV compared with the code (`code_check`, D-048)

Shown next to each skill; computed from its links, stored nowhere, and never a status.

| `code_check` | When |
|---|---|
| `backed_by_code` | On the CV, and a `repo_code` or `repo_language` link supports it |
| `trace_only` | On the CV; the repos only mention it (dependency, README, or weak code or language links) |
| `cv_only` | On the CV; nothing in the repos |
| `code_only` | Not on the CV, but a `repo_code` or `repo_language` link supports it |
| `not_checkable` | On the CV, and code can't show it: categories `soft`, `spoken_language`, `practice`, `area` with no code link |
| null | No repo is imported, or none of the above |

"On the CV" = any link of a `cv_*` type, except `cv_education`, a `wants_to_learn` or an inferred one, and except typed experience (`location.typed`). A `certificate` link counts too when it is only a line on the CV or LinkedIn export (`location.section`), not an uploaded certificate or one whose link was checked.

**Described by the student only (D-050, D-051).** A `demonstrated` skill is shown as **"Described by you"** when at least one link supports it and every supporting link is the student's own words (`self_described`, computed when read). The student's own words are:

- everything "on the CV", as defined above;
- what the student typed in the app: `manual_project`, typed experience (`location.typed`) and `user_added`;
- the text of the student's own website: `portfolio_project` (M18.12).

Not a repository's code, an uploaded or checked certificate, a self-test or a confirmation. Unlike `code_check`, this needs no imported repo and is the same for every category; weak links don't count. A match whose required skills rest only on such words is labelled the same way (`self_described_only`). It is a display rule only:

- The status stays `demonstrated`. Section 4, confidence, stored data, matching, scores and what the agents are told about the student's own matches don't change. Other statuses keep their label.
- Recruiters read "Described by the candidate", only for students whose consent covers it ([sharing.md](sharing.md) section 2). The Matching Agent is told when it compares candidates. Universities still see the status.
- The profile history keeps the status of the moment, so it says "demonstrated", with a sentence that explains it.
