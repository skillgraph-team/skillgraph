# Final report: draft sections

_M10.5 draft, 2026-12-13, updated 2026-12-23 (M18.7), for the team to edit into the final report. It covers the system, its architecture, the multi-agent design, the evaluation and the limitations. Problem, market and business model come from [PROJECT_REPORT.md](PROJECT_REPORT.md) and `docs/research/`. Each section links the document with the details._

## 1. What we built

**SkillGraph checks a student's CV against their code.** It is an evidence-based skills platform for students and recent graduates, with an interface in English, French and Arabic (right-to-left). This first version is for computer science and AI students, whose work is mostly code; the wider idea is to check a CV against the person's own work in any field (D-032). A student uploads a CV and gives a GitHub username; SkillGraph lists their skills and links each to its evidence with a status (claimed, demonstrated, assessed, unverified). It then shows three lists:

- **Backed by your code:** skills on the CV that the code uses, with a link to the lines.
- **Only on your CV:** skills no code shows, to back up with a project or be ready to explain.
- **In your code but missing from your CV:** skills to add.

To do this, it reads up to 12 code files in each public repository and checks, file by file, whether the student has commits in it. A team repository the student adds by name counts too, for the files they worked on. AI tools credited in commit messages are shown as information and change nothing (D-048).

SkillGraph also matches the profile with internship postings (the 33 it holds today are made up), explains each match and its gaps, says when a match rests only on what the student describes, and suggests next steps. Students can practise a skill with a timed self-test or a practical task, print a report, and choose what verified employers may see. Employers search pseudonymous candidates and send contact requests; institutions see skills figures for groups of at least 10 students.

How it meets the original objectives:

| Objective (PROJECT_REPORT.md §2) | What SkillGraph does |
|---|---|
| 1. Evidence-based profiles | CV (PDF or Word), LinkedIn export, public GitHub repositories (their code included), certificates, a portfolio site, and typed projects and experience. Every skill keeps references to its evidence; no skill without a source. |
| 2. Evaluate and organise skills | Each piece of evidence is judged (`supports` / `weak`, with a reason); the status and confidence follow fixed rules ([design/evidence-model.md](design/evidence-model.md)). Skills sit in a taxonomy with parent skills, shown as a graph. |
| 3. Match with opportunities | 33 made-up internship postings, written to look like typical ones; requirements read from the posting text; each match is `strong`, `partial` or `weak`, with what's matched, to strengthen or missing. |
| 4. Development recommendations | One next step per gap: a small project that would show the skill, or a learning resource. |
| 5. A practical multi-agent system | Five specialised agents under a custom orchestrator, with a message envelope, retries, run limits, a step-by-step run log, and the rules as fallback (section 3). |

## 2. Architecture

A React frontend talks to a FastAPI backend; PostgreSQL stores everything. Inside the backend, only the services layer writes to the database. The fixed rules (skill finders, status rules, rule-based matching) and the agents both work on plain data and return checked results, and all language-model calls go through one client that supports several providers (Gemini hosted, a local model as fallback) and replays recorded answers in tests. Details and a diagram: [architecture.md](architecture.md).

Design choices worth reporting:
- **Rules first, agents second.** A student has a profile seconds after uploading a CV, in one click; the agents improve it in the background.
- **Model-agnostic.** The answer shape is stated in the prompt and checked on return, so changing provider is a setting (D-005).
- **Privacy by design.** SkillGraph shows employers no quotes and no code, and a name and contact details only if the student accepts. A student can also choose to share a GitHub profile or a practical task; institutions only see groups of 10 or more.

## 3. The multi-agent design

Five agents each do one narrow job: **Profile** (find skills in text), **Evidence Evaluation** (judge the evidence that has to be read: sentences and doubtful code; fixed rules decide the facts), **Opportunity** (read a posting's requirements), **Matching** (categorise and explain a match) and **Development** (next steps for gaps). Two more serve other users: **Assessment** drafts quiz questions for human review, and **Training** suggests courses to institutions from cohort figures.

- **The loop** runs one agent: a strict answer shape, at most 3 steps, and answers that may cite only the ids they were given. Untrusted text (CVs, postings) is passed in data blocks that are never treated as instructions.
- **The orchestrator** runs a plan of steps, passes results along in a common message envelope, retries failures (3 attempts, growing waits), and replaces an optional step that still fails with the rules' result. Every run has a budget of calls, tokens and seconds.
- **Three workflows:** build a profile, find internships (end to end, the example of PROJECT_REPORT.md §5.2), and re-match one posting.

Details: [agents.md](agents.md).

## 4. Evaluation

We built a test set of 17 made-up profiles (11 English, 6 French CVs), 244 labelled skills and 57 labelled profile × posting pairs, and ran the agents 3 times on all of it, with the rules as the baseline. Full results: [evaluation.md](evaluation.md).

| | Rules | Agents |
|---|---|---|
| Skills found (F1) | 95 % | 94 % |
| Right evidence status | 75 % | **88 %** |
| Right status, French CVs | 60 % | **90 %** |
| Top-ranked internship relevant (precision@1) | 94 % | 96 % |
| Postings called `strong` per run (precision) | 12 (100 %) | 21–23 (94 %) |
| Time per profile, both analyses | instant | about 4 minutes (before the calls were batched, T-447; not measured again in a saved run) |

These profiles contain no code files, so this table measures reading CVs and repository facts, not reading code.

With failures injected on purpose, every job finished at a 10 % failure rate; at 30 %, 11 of 12 finished, and the one lost run saved nothing, so the student kept the rules' profile.

**Reading code** (2026-12-23): 12 other made-up students with code in their repositories, 98 expected skills, 68 of them demonstrated by the repositories. Their author, another AI agent, hadn't seen the code finder, and this was its first run on them.

| | Without code | With code, rules | With code, agents |
|---|---|---|---|
| Expected skills found | 53 % | 90 % | 90 % |
| Demonstrated skills recognised | 18 of 68 | 59 of 68 | 59 of 68 |
| Called demonstrated without a label that says so | 0 | 6 | 6 |
| Skills found that must not be | 0 of 31 | 0 of 31 | 0 of 31 |

These numbers show that SkillGraph follows its own evidence rules on small examples. They don't show how often it is right about real students: the same kind of AI wrote the system, the repositories and the expected answers. And they say nothing about understanding: code shows that a project uses a skill, not that the student understands it.

**Main findings:** the agents' value is in **judging evidence** (especially in French) and **explaining matches**; finding skills and ranking postings, the rules were already strong. On code, the agents did no better than the rules. The cost is **time**, and dependence on the model's availability.

## 5. Limitations

- **Code isn't understanding.** Code shows that a project uses a skill, not that the student understands it. Much code is now written with AI, and SkillGraph only sees that when a commit message says so.
- **Who wrote the code is GitHub's answer.** A file counts as the student's when they have a commit in it. Git can't say who wrote which line, and a teammate's work committed under the student's name looks like the student's. Giving a username doesn't prove the account is yours (D-009).
- **Only public repositories, and at most 12 files of each.** "No code shows it" means "not in what we read".
- **A CV sentence still counts.** A sentence describing concrete work gives *demonstrated* without any code: 97 of the 118 *demonstrated* test labels rest on CV sentences only (D-048). A test with 18 simulated students shows the price: 69 of their 72 false claims got *demonstrated* from the agents, because the CV sentence was convincing, while the comparison with the code left 64 of the 72 unconfirmed. So SkillGraph says "Described by you" when nothing but the student's own words supports a skill, and recruiters read "Described by the candidate" once the student has agreed to share that. In a second run, 65 of the 71 false claims the agents called *demonstrated* would read "Described by you"; so would all the real work whose code is private, because the label says what a skill rests on, not who is lying.
- **Small, made-up test data**, and one author, an AI (Claude Code), wrote the rules, the prompts, the labels, the test repositories and their expected answers; there was no second labeller.
- **Mixed models:** free-tier limits meant many agent calls were answered by a smaller local model, which lowered the agents' scores.
- **Failure-recovery runs:** one run per failure rate, on 6 profiles.
- **Not measured:** the quality of written explanations and next steps (checked by hand only), Arabic CVs (Arabic is an interface language), paid models.
- **Product limits:** the 33 postings are made up (no real postings, no live job feed); self-tests are unsupervised, so a chatbot could answer them; real users have not used it yet (pilots with students, recruiters and an institution are planned: M11.11, M14.8, M15.6).

## 6. Next steps

- Check code reading with real people who say whether each skill is right and whether they could explain it (`python -m eval.people`).
- Real internship postings.
- Other fields, such as mathematics and biology (M17). Each needs its own skill list, its own kinds of evidence and its own test data; code reading doesn't carry over.
- Card payments (activation codes work today).
- Pilots with real students, recruiters and an institution, then a second labeller for the evaluation set.
