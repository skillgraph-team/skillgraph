# Labeling guide

How the correct answers (labels) for the test profiles are written (M1.6). The labels are the answer key: every skill-accuracy number in the evaluation compares a system's output with them. They follow `docs/design/evidence-model.md` (D-006); if this guide and the evidence model disagree, the evidence model wins.

**Who labels:** Claude Code, from the evidence model alone, before any system is run on the profiles (D-036). Each label has a one-line reason, so anyone can spot-check it.

## 1. Which skills get a label

A profile gets one label per skill from the skill list (`backend/app/skills/data/skills.csv`) that its evidence **names**:

- The skill's name or alias appears in the CV or in a repo's README, topics or dependency files (`aliases.csv` is the dictionary of names; obvious variants count too: "debug" for Debugging, "Containerized" for Containerization).
- GitHub reports a language for an owned repo or fork that is a skill, directly ("Python") or through `github_languages.csv` ("Blade" → Laravel, "HCL" → Terraform).
- It's named in any section: skills list, summary, experience, projects, education, certificates, spoken languages, interests.
- **The words must mean the skill there.** A product name that contains a skill's word doesn't name that skill ("Cloud Firestore" isn't cloud computing, "React Testing Library" isn't software testing, "UI Toolkit" isn't UI design, « tableau de bord » isn't Tableau). Neither does a word that is part of another skill's name: the "API" in "REST API" names REST APIs, not API design. Implementing a login ("JWT authentication") isn't identity and access management.

Not labeled:
- **Skills that are only inferred** ("Python + REST API + PostgreSQL" → backend development) when nothing names them. The evidence model makes them unverified · low (section 3.3); scoring ignores a system's inferred-only skills rather than counting them as wrong (see 4).
- Things that aren't on the skill list (Maven, STM32, Zabbix, GLPI). If the skill list grows, re-check the labels.
- A repo's `description` field: it isn't an evidence type.

A skill named only weakly is **still labeled**: as unverified · low. Finding it is part of recall.

## 2. How to label one skill

1. **List its evidence**, one link per (source, type): the CV is one source, each repo is another. If the same source and type mention the skill several times, keep the strongest judgement (a supporting mention beats a weak one).
2. **Judge each link** with section 3 of the evidence model: `supports` or `weak`, with a reason code.
3. **Read status and confidence** off sections 4 and 5. Never "by feel". `assessed` never appears (D-014).
4. **Write the reason**: what decided the status and how many independent supporting links there are.

A test (`backend/tests/eval/test_labels.py`) recomputes every status and confidence from the label's links with the app's rules, and re-checks every repo-language link against the profile's real shares.

## 3. Judgement calls, decided once

| Situation | Judgement | Example |
|---|---|---|
| A role the person is **looking for** ("looking for a backend internship") | `weak`, `wants_to_learn` | p01 backend development: unverified · low |
| A role the person **is** ("Front-end developer", "Software engineer") in the summary | `supports`, `named_in_summary` | p03 frontend development: claimed · medium |
| A degree or field of study, wherever it's written ("Master's student in Data Science") | `weak`, `education_only` | p02 data science: unverified · low |
| A **job title** in the experience section ("Data analyst intern", "Stagiaire développeur web") | `supports`, `concrete_work`: the person did that job | p02 data analysis: demonstrated · medium |
| "Familiar with X", "notions de X", "X basics" **in a skills list** | `supports`: the list names it at some level (3.2) | p06 Docker, p12 Docker: claimed · medium |
| "Familiar with", "exposure to" **in experience or a project** | `weak`, `vague_mention`, which still makes it claimed | p05 Kafka: claimed · low |
| "Interested in learning X", "Envie d'apprendre X" | `weak`, `wants_to_learn` | p02 Spark: unverified · low |
| Spoken languages listed on the CV | `cv_skills_list`, `supports` | p01 English: claimed · medium |
| A certificate listed on the CV | `certificate`, `supports` when it names the skill or is clearly about it | p07 AWS, cloud computing |
| A skill used in a **project's** text but not named as the person's ("a classmate wrote the Node.js back end") | `weak`, `vague_mention`. The rules make this claimed · low. See note below. | p03 Node.js |
| A language under 10 % of a repo, or any language of a fork | `weak` (`language_share_low` / `forked_repo`) | p06 Python |
| README, topics, dependency files, course names | always `weak` (context only) | |

**Note on p03 Node.js.** The evidence model makes any non-inferred weak link in a CV project a claim. Here the text says someone else did the work, so a person would say the skill isn't claimed at all. The label follows the evidence model as written (claimed · low). Changing that is a change to the evidence-model contract (owner: Rasen).

## 4. How the evaluation uses the labels (for M4.7)

- **Skill found:** a system's skill counts as correct when the label set has that skill id. A skill whose links are all `inferred_from_related` is **left out of scoring** (neither right nor wrong), because inferred skills aren't labeled (section 1).
- **Status and confidence accuracy:** compared only on skills both the system and the labels have.
- Each label's links can also score link judgements (`supports` / `weak`) if a later slice wants that.

## 5. Real profiles

Real, consented profiles are labeled the same way, into `backend/eval/data/private/labels/` (never committed, D-013). Their results are reported separately, and only as scores.
