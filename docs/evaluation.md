# Evaluation: how well SkillGraph's agents work

_M9.4. Written 2026-12-13 from the runs in `backend/eval/results/runs/` (M9.2) and the failure-recovery runs (M9.3). Every number below comes from `backend/eval/results/final.md` or `recovery.md`, unless it says otherwise. Section 6b (reading code) was added on 2026-12-23 (M18.7)._

## The short answer

SkillGraph does its analysis with a **multi-agent system**: an orchestrator hands the work to five specialised agents (Profile, Evidence, Opportunity, Matching, Development), with retries and checks between them. **Fixed rules** (no AI) give the quick first pass and take over any step an agent can't finish. This page measures the agents against the correct answers, with the rules as the baseline, because the rules are what a student gets without the agents.

1. **The agents judge evidence much better than the rules.** They give a skill the right status (claimed / demonstrated / unverified) 88 % of the time, against 75 % for the rules; on French CVs 90 % against 60 %. They find about the same skills (F1 94 % against 95 %). "Right" means that the CV's words are read correctly, not that they are true (section 6c).
2. **Matching is good with or without the agents.** The agents rank a relevant internship first 96 % of the time, the rules 94 %. The agents call more postings a `strong` match, at slightly lower precision.
3. **Failures don't lose work, up to a point.** With 10 % of AI calls failing on purpose, every job still finished. With 30 %, 11 of 12 jobs finished; the one that didn't (a profile job) saved nothing, so the student kept the rules' profile.
4. **The cost is time.** About 4 minutes a profile for both jobs, and 38 seconds per internship matched. Money: $0 (free models).

Section 6 says where the agents paid off and where they didn't; section 7 lists the limits (please read it before quoting a number).

**Read these numbers with three things in mind.** The students and the 33 postings are made up. The 17 profiles contain no code files: sections 2 to 6 measure reading CVs and repository facts, and section 6b measures reading code. And the agents' time and number of calls were measured before the Evidence Agent judged skills in batches (T-447): a check on 2026-12-22 counted 72 AI calls to build the 17 profiles, against 306–340 in the runs below; it isn't in the saved results.

## 1. How we measured

### The test data

- **17 made-up student profiles** (`backend/eval/data/profiles/`): 11 with English CVs and 6 with French CVs. They differ in level (second-year student to recent graduate), field (backend, data science, mobile, DevOps, security, embedded, games…) and evidence: 4 have only a CV, 10 also have some GitHub, 3 have a rich GitHub.
- **244 labelled skills**: for each profile, each skill it really has, with the correct status and confidence, and a one-line reason. These are the "correct answers" for skill finding.
- **33 made-up internship postings** (`backend/eval/data/opportunities/postings.json`), and **57 labelled profile × posting pairs** (relevant or not, with a reason): 3 or 4 per profile.
- **CVs are English or French only.** Arabic is an interface language (D-030), so every "by language" table has English and French rows.

### The two jobs

- **Skills found (the profile job):** read the CV and GitHub, list the skills, and give each one a status and confidence.
- **Find internships (the matching job):** rank each profile's labelled postings and call each one `strong`, `partial` or `weak`. Both the agents and the rules start from the **same profile** (the rules' one), so the matching numbers measure the matching work alone (D-038).

### The numbers

| Number | What it means |
|---|---|
| Precision / recall / F1 | Of the skills listed, the share that are correct (precision); of the correct skills, the share listed (recall); F1 balances the two. |
| Status accuracy | Of the correct skills found, the share with the right status. |
| Confidence accuracy | The same for the confidence (low, medium, high). |
| Precision@1, @2 | Of the 1 (or 2) postings ranked first, the share labelled relevant. |
| Strong precision | Of the postings called `strong`, the share labelled relevant. |
| Completion rate | Jobs that ended with a result. |
| Failure rate | Agent steps that still failed after their retries (the rules then fill in, where the step allows it). |

### The runs

The agents ran **3 times** over all 17 profiles, on **Gemini 3.5 Flash-Lite**, falling back to a **local qwen2.5:7b** model (through Ollama) when Gemini's free daily quota ran out (D-034). Each agent cell is the mean over the 3 runs, ± the standard deviation, then the lowest and highest run. The rules give the same answer every time, so they have no spread.

To reproduce: `cd backend && uv run python -m eval.run --system <baseline|multi> --run <N>` (the agents need `LLM_MODE=live`), then `uv run python -m eval.summary`. Failure recovery (section 5): add `--inject-failures 0.1 --seed 1 --profiles p01,p03,p05,p12,p14,p16 --pace 5` to the `multi` run, then `uv run python -m eval.recovery`.

## 2. Skills found (the profile job)

| | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| Rules (baseline) | 95 % | 95 % | **95 %** | 75 % | 78 % |
| Agents | 91 % ± 0 | 97 % ± 1 | 94 % ± 0 | **88 % ± 1** (86–89) | **87 % ± 0** (87) |

Three labels were corrected on 2026-12-23 (section 7) and every table here was recalculated from the same saved runs. In two of the agents' runs the status they gave to one of the three skills wasn't saved, so it counts as wrong.

By CV language:

| | Language | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|
| Rules | English | 95 % | 83 % | 85 % |
| Agents | English | 94 % ± 0 | 87 % ± 2 | 86 % ± 1 |
| Rules | French | 96 % | 60 % | 64 % |
| Agents | French | 94 % ± 1 | **90 % ± 1** | **88 % ± 1** |

```mermaid
xychart-beta
    title "Skills with the right status (%)"
    x-axis ["Rules: English", "Agents: English", "Rules: French", "Agents: French"]
    y-axis "Right status (%)" 0 --> 100
    bar [83, 87, 60, 90]
```

**What it means:**

- **Finding skills is not the hard part.** The rules already find 95 % of the labelled skills, because the skill list has the names and aliases people write. The agents find slightly more (recall 97 %) but also list a few skills the labels don't have (precision 91 %), so their F1 is 1 point lower.
- **Judging the evidence is the hard part, and the agents do it much better.** Telling "Python, listed in the skills section" (claimed) from "built an API in Python, in their own repository" (demonstrated) needs reading, not keyword matching. The Evidence Agent gets 13 points more statuses right overall.
- **The gain is largest in French.** The rules' patterns for "what counts as concrete work" were written mostly from English examples and get only 60 % of French statuses right. The agents read both languages about equally well (90 % French, 87 % English).
- **The runs agree with each other.** The agents' spread is 0–2 points from run to run, so these differences aren't luck.

## 3. Matching (the "Find internships" job)

| | Precision@1 | Precision@2 | Strong precision | Postings called `strong` a run |
|---|---|---|---|---|
| Rules (baseline) | 94 % | **88 %** | **100 %** | 12 |
| Agents | **96 % ± 3** (94–100) | 84 % ± 2 (82–85) | 94 % ± 5 (90–100) | 21–23 |

By CV language:

| | Language | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|---|
| Rules | English | 100 % | 91 % | 100 % |
| Agents | English | 100 % ± 0 | 88 % ± 3 | 95 % ± 4 |
| Rules | French | 83 % | 83 % | 100 % |
| Agents | French | 89 % ± 10 (83–100) | 78 % ± 5 | 92 % ± 7 |

```mermaid
xychart-beta
    title "Matching, mean of 3 runs (%)"
    x-axis ["P@1 rules", "P@1 agents", "P@2 rules", "P@2 agents"]
    y-axis "Relevant (%)" 0 --> 100
    bar [94, 96, 88, 84]
```

**What it means:**

- **Both are good at this, and the differences are small.** Each run ranks 17 profiles, so one profile moving changes precision@1 by 6 points.
- **The agents fix the rules' one top-ranking mistake** (French profile p17, ranked wrong by the rules every time, right by the agents in every run), but in 2 runs of 3 they ranked a wrong posting first for another French profile (p14).
- **The agents are more generous.** They call almost twice as many postings `strong` (21–23 a run against 12), which tells a student about more good fits, at slightly lower precision (94 % against 100 %). Each `strong` call comes with a written explanation of the match and its gaps, which the rules can't give.
- **Part of the agents' misses come from the model, not the design.** 46–76 % of the agents' calls were answered by the smaller local model once Gemini's quota ran out. On the profiles the agents ran entirely on Gemini (18 profile-runs), precision@1 was 100 %, precision@2 86 %, and 30 postings called `strong` at 93 % precision. These are small, non-random groups (the profiles each run reached before the quota ran out), so treat this as a hint, not a result. (How: each run's JSON says which models answered each profile, in `answered_by.profiles`; the profile-runs with no `ollama` entry were pooled.)

## 4. Time and cost

| | Completion | Failure rate | Seconds a profile | AI calls a profile | Tokens a profile |
|---|---|---|---|---|---|
| Rules | 100 % | – | 0 | 0 | 0 |
| Agents (both jobs) | 100 % | 5 % ± 1 | 247 ± 40 | 31 ± 2 | 80,978 ± 4,682 |

The matching job alone, per posting matched: **3 agent steps, 4 AI calls, 13,745 tokens, 38 seconds.**

**What it means:**

- **The cost is time.** Each agent step waits for the one before it, so a profile takes about 4 minutes for both jobs. That's fine for a background analysis the student comes back to (which is how the app runs it: the rules build the profile in seconds, and the agents' run replaces it when it finishes), but not for an instant answer.
- **Each agent gets only what it needs**, so no single call carries everything; on a paid model the token count, not the number of calls, sets the price.
- **Failure rate 5 %:** about 1 agent step in 20 still failed after its retries. The rules filled in each one, and no job was lost (completion 100 %).
- **Money: $0 for every run** (free tiers and a local model, D-034).

## 5. Recovering from failures (M9.3)

We made a share of the AI calls fail on purpose (`backend/eval/faults.py`): half as "model unavailable" (the step is retried, 3 attempts), half as an answer that isn't valid JSON (one repair request, then a retry). One run at 10 % and one at 30 %, on 6 profiles (p01, p03, p05, p12, p14, p16: 4 English, 2 French), against the same profiles' 3 normal runs.

| Calls made to fail | Runs | Calls failed | Completion | Failure rate (agent steps) | Skills F1 | Precision@1 | AI calls a profile |
|---|---|---|---|---|---|---|---|
| 0 % | 3 | 0 % | 100 % | 3 % | 94 % | 89 % | 29 |
| 10 % | 1 | 11 % | 100 % | 4 % | 93 % | 100 % | 40 |
| 30 % | 1 | 33 % | 92 % (11 of 12 jobs) | 12 % | 90 % | 100 % | 42 |

```mermaid
xychart-beta
    title "Agent steps still failed after retries (%)"
    x-axis ["0 % made to fail", "10 %", "30 %"]
    y-axis "Failed steps (%)" 0 --> 20
    bar [3, 4, 12]
```

**What it means:**

- **Retries absorb most failures.** At 10 %, retries and repairs turned 11 % failed calls into only 1 point more failed steps, and every job finished. The price is more calls: 40 a profile instead of 29.
- **At 30 %, one job was lost.** p14 has 7 skills, so its evidence is judged in a single Evidence Agent batch, and that batch failed all its attempts. A failed batch normally falls back to the rules for its skills, but when *every* batch fails the agents have judged nothing, so the run ends `failed` and **saves nothing** (by design, `build_profile_workflow.py` step 4): in the app, the student keeps the profile they had and can run the analysis again. Every other failed step was filled in by the rules (a failed Profile Agent step keeps the rules' findings for that source), so those jobs finished.
- **The F1 drop is that one lost job.** At 30 %, p14 scored 0 (7 skills missed); the other 5 profiles found every labelled skill, and their F1 alone is 94 %, the same as without failures.
- **Matching held up:** precision@1 100 % in both fault runs. Don't read that as "failures help": see the next point.
- **Read the rows with care (T-418).** The normal runs had 45–75 % of calls answered by the local model; the fault runs were almost all Gemini (10 %: 19 of 213 calls local; 30 %: none). So the fault runs' quality and speed partly reflect the better, faster model, and *seconds a profile* isn't comparable across rows (left out of the table; it's in `recovery.md`). And each failure rate is **one run**, so a single unlucky step moves a row.

## 6. Where the agents paid off, and where they didn't

**Paid off:**

- **Evidence judgement**, the core of an evidence-based profile: 13 points more statuses right than the rules overall, 30 points more on French CVs. Every status comes with the evidence it relied on and a reason, so a student (or recruiter) can check it.
- **No lost work in normal use.** A step that fails is retried, and an optional step then falls back to the rules for that step only. Every job finished in all normal runs, and at 10 % forced failures.
- **More, explained matches.** About twice as many `strong` matches, each with an explanation and gaps, at 94 % precision.

**Didn't pay off:**

- **Skill finding.** The rules already find 95 % of skills; the agents find a few extra that the labels don't have, for an F1 1 point lower.
- **Matching accuracy.** On ranking, the agents were about as good as the rules (precision@1 96 % against 94 %, precision@2 84 % against 88 %).
- **Speed.** About 4 minutes a profile. The app softens this: the rules' profile takes seconds, and the agents run in the background.
- **Sensitivity to the model.** Many calls means hitting free-tier limits sooner and depending more on the fallback model, which is where most of the agents' matching misses came from.
- **A profile whose every Evidence batch fails loses the run.** A small profile has a single batch, so at high failure rates one unlucky batch ends the analysis with nothing new saved (the rules' profile stays).

**Conclusion:** on this data, the agents' measurable value is in **judging evidence** and **explaining matches**; their cost is **time** and dependence on the model's availability. The rules remain a strong, instant first pass and a safe fallback.

### New sources (M12.9)

A separate small check (`python -m eval.new_sources`, results `eval/results/new-sources-*.{json,md}`) runs certificates (checked, mismatched and unchecked links), a French portfolio site and a LinkedIn export through the rules and the agents (Gemini 3.5 Flash-Lite, 22 calls, 106 s). Three made-up profiles, 15 expected skills: **both found all 15, none of the forbidden ones, and both gave the checked AWS certificate claimed · high and the mismatched one unverified · low** (D-043). Where they differ is judgement: on the portfolio, the agents called React and MongoDB *demonstrated* ("une application web en React qui affiche…") where the rules said *unverified*; on the LinkedIn export, the agents called the Excel certification *claimed* where the rules said *unverified*. Too small to rank anything; it shows the new sources work end to end in both.

## 6b. Reading code (M18.6)

Since M18, SkillGraph reads up to 12 code files a repository and finds the skills used in them (D-048). This separate check asks one thing: does it judge code the way the evidence model says?

**The data:** 10 made-up students whose repositories contain code (`backend/eval/data/code_repos/`), with 89 expected skills, 54 of them demonstrated by the repositories. The traps include an import that is never used, a skill named only in a comment, an untouched starter project, a teammate's file and a fork. There is no CV: only the repositories are checked.

```
cd backend
uv run python -m eval.code_reading --system rules
LLM_MODE=live uv run python -m eval.code_reading --system agents --only gemini --pace 5
```

**Results on the first set** (2026-12-23, `backend/eval/results/code-reading-rules.md` and `code-reading-agents.md`; the agents ran on Gemini 3.5 Flash-Lite only, 22 calls, 143 s):

| | Without code | With code: rules | With code: agents |
|---|---|---|---|
| Expected skills found (recall) | 72 % | 93 % | 93 % |
| Demonstrated skills recognised as demonstrated | 13 of 54 | 49 of 54 | 49 of 54 |
| Judged right (supports or weak), of the labelled skills found | 69 % | 98 % | 96 % |
| Called demonstrated when they shouldn't be | 0 | 1 | 2 |
| Skills found that must not be (forbidden) | 0 | 0 | 0 |

- "Without code" is what SkillGraph could say before M18: language shares, packages and READMEs. It's the rules' result, because nothing is left for the agents to judge.
- One agent case (c04) was run again because the model's provider was down.
- The wrong *demonstrated*: Angular from an untouched starter project (rules and agents), and Django (agents). Missed: Kafka, Redis, SQL, EC2, S3 and SQL Server.
- **The agents did no better than the rules here.** One run, ten students: too small to rank them.

### The independent set: the numbers to quote

The mistakes above were then used to improve the finder, so it needed new repositories for a fair check. Another AI agent, which hadn't seen the finder, its rules or its results, wrote 12 other made-up students and their expected answers (`backend/eval/data/code_repos_heldout/`): 98 expected skills, 68 of them demonstrated, and 31 that must not be found. The answers were committed before the first run (`--held-out`, 2026-12-23, `code-reading-heldout-rules.md` and `-agents.md`; the agents made 23 calls in 136 s on Gemini 3.5 Flash-Lite).

| | Without code | With code: rules | With code: agents |
|---|---|---|---|
| Expected skills found (recall) | 53 % | **90 %** | **90 %** |
| Demonstrated skills recognised as demonstrated | 18 of 68 | **59 of 68** | **59 of 68** |
| Judged right (supports or weak), of the labelled skills found | 72 % | 97 % | 97 % |
| Called demonstrated without a label that says so | 0 | 6 | 6 |
| Skills found that must not be (forbidden) | 0 of 31 | 0 of 31 | 0 of 31 |

- **Of the 6, three contradict a label.** Both: JUnit from a generated example test, and Kubernetes from an untouched Helm chart. The rules also accepted a Terraform file that is all comments; the agents refused it, but accepted an untouched Symfony project that the rules refused. The other three (SQL, TypeScript, Node.js) have no label; the author had listed closely related cases as unsettled.
- **The agents did as well as the rules, not better.** Over both sets they judged 4 of 189 skills differently. Their gain is on CV sentences (section 2), not on code.
- **This was the only independent run.** The finder has been corrected on these repositories since, so a later score on them says little.

**What these numbers don't say:**

- The same kind of AI wrote the system, these repositories and their expected answers. They show that the system follows its own rules on 22 small examples, not how often it is right about real students.
- Code shows that a project uses a skill, **not that the student understands it**. Much code is now written with AI.
- A file counts as the student's when they have a commit in it. Git can't say who wrote which line, and a teammate's work committed under the student's name looks like the student's. No case here measures that.
- Only public repositories are read, and at most 12 files of each. How well those files are chosen isn't measured: the files are given.

### After the split: rules for facts, the agent for language (M18.8)

Since D-049 the Evidence Agent is asked only about sentences and doubtful code; the rules decide the rest. Both versions were run on 2026-12-23 with Gemini 3.5 Flash-Lite only, on the same 17 made-up profiles as section 2 and the same 22 made-up students as above.

| | Before | After |
|---|---|---|
| **Code, 22 students (one run each):** calls | 37 | **14** |
| Tokens read by the model | 173,266 | **36,933** |
| Time without the pacing | 172 s | **29 s** |
| Skills found, judged right, called demonstrated wrongly | | the same |
| **CVs and projects, 17 profiles (one run before, two after):** calls | 65 | 58 and 64 |
| Tokens read by the model | 218,574 | 180,545 and 192,913 |
| Time without the pacing | 196 s | 199 s and 184 s |
| Status right, of the skills found | 88.8 % | 91.7 % and 91.7 % |
| French only | 88.9 % | 91.2 % and 91.4 % |

- **It saves work on code, and little on CVs.** The 17 profiles contain no code, and their sentences still go to the agent.
- **It didn't lose accuracy. Don't say that it gained any:** 3 points are about 7 skills of 242, and there is only one run from before. Two identical runs also differ by a few skills.
- The scores on code are the same 100 % as before the split, on sets the finder has been corrected on: they show that nothing was lost, not how good it is. The numbers to quote stay those of the independent run.
- One of the runs met Gemini's request limit after 12 profiles and was finished a few minutes later.

### Checking with real people

```
cd backend
uv run python -m eval.people make --id a1 --cv <file> --github <username> [--repo owner/name]
uv run python -m eval.people score
```

- `make` reads a consenting person's CV and public repositories, runs the rules, and writes a private sheet with one row per skill. The person says whether each skill is right, whether they could explain it to an interviewer, and which skills are missing. The sheet stays in `backend/eval/data/private/`, which git ignores (D-013); `--id` is a code that doesn't say who it is.
- `score` adds up the filled-in sheets and writes totals only to `backend/eval/results/people.md`: how many skills are right, partly right or wrong for each status, how many were missed, and **how many skills shown in people's code they couldn't explain**.

No results yet.

## 6c. Real work or false claims? (M18.9)

Eighteen simulated students whose real skills were fixed **before** their CV was written, some of them exaggerating or lying (`backend/eval/data/students/README.md`). The AI authors had not seen how SkillGraph works, other agents checked the truth, and the students were committed before the first run. These are simulated students with known answers, **not user testing**.

| First run, 280 skills | Rules | Agents (Gemini) |
|---|---|---|
| False claims **not** confirmed by code | 64 of 72 | 64 of 72 |
| Skills really in their code, recognised there | 93 of 128 | 93 of 128 |
| False claims whose status is *demonstrated* | 33 of 72 | **69 of 72** |
| Wholly invented work whose status is *demonstrated* | 6 of 27 | **26 of 27** |

- **Checking the CV against the code works.** No invented skill was confirmed by code. The 8 false claims that got through are 6 exaggerations (mostly tiny configuration files) and 2 languages that only a teammate had written.
- **The status alone doesn't catch a false claim.** A CV sentence describing concrete work is enough for *demonstrated*, by the evidence rules. The agents read such sentences better than the rules, so they also believe well-written false ones more often. Their lead in section 2 is about reading what a CV says, not about whether it is true.
- **Nobody could tell an invented project from a private one** with only a CV and repositories. 33 of the 38 real but private skills are *demonstrated* too, on the same kind of evidence.
- **Missed:** of the 35 real skills not recognised in code, 13 (rules) are broad skills that aren't checked against code; the others weren't found or weren't recognised in the file.
- **Fixed because of this test:** a language that only teammates wrote no longer counts for the student, and a short configuration file now goes to the agent instead of counting as clear use. Run again after the fixes (2026-12-24), the rules and the agents both confirm 6 false claims by code instead of 8, and still 93 of 128 real skills. The 6 left are exaggerations; the short configuration files (Docker, Kubernetes, Ansible) still get through, with the agents too.
- **The fixes didn't make the agents more suspicious of a CV:** 71 of 72 false claims have the status *demonstrated* after them, against 69 before. The difference is within what one more run can change.
- **What the student now reads (D-050, M18.11):** "Described by you" instead of "Demonstrated" when nothing but the student's own words (the CV, their website or what they typed in the app) supports a skill. Recruiters read "Described by the candidate", for students who agreed to share that. The status, and so the numbers above, don't change. In the agents' second run, the screens would show:

  | Second run, status *demonstrated* | "Demonstrated" | "Described by you" |
  |---|---|---|
  | False claims (71) | 6 | 65 |
  | Real skills that are in their code (104) | 93 | 11 |
  | Real skills whose code is private (34) | 0 | 34 |

  The label doesn't say who is lying: real private work reads the same as an invention.
- **Limits:** one run before the fixes and one after; AI authors of the same family as the one that wrote SkillGraph; the files are given, so choosing files on GitHub isn't tested. Any score after a fix made because of this test is no longer independent: **64 of 72 is the number to quote.**

## 7. Limitations: read before quoting a number

1. **One author wrote the rules, the prompts and the labels.** Claude Code wrote the rules, the agents' prompts and the correct answers (D-036), from the same evidence model. The labels therefore share that author's reading, which favours the rules; their high skill-finding score (95 %) partly reflects this. Other AI models have since labelled the same profiles without seeing the answers (below); no person has.
2. **Small, made-up data.** Students and postings are made up. 17 profiles, 244 skills, 57 labelled pairs, 3–4 postings per profile. One profile is 6 points of precision@1. Real CVs are messier.
3. **Mixed models.** The agents' runs fell back from Gemini to a smaller local model when the free quota ran out (46–76 % of calls in the normal runs, almost none in the fault runs). D-034 meant eval runs to use one model; the quota made that impractical, so the results mix the design with the model.
4. **One run per failure rate** in section 5, on 6 profiles.
5. **Matching starts from the rules' profile** (D-038). The numbers don't show how mistakes in the agents' own profile would carry into their matches in the app.
6. **Coarse ranking numbers.** Ranking 3–4 postings per profile only tells you so much; precision@3 is the same for any run that finishes, so it isn't reported.
7. **Not measured here:** the quality of the written explanations and next steps (judged by hand in M7.4 and M8, not scored), Arabic CVs (none, D-030), and paid models (the code is model-agnostic; only free ones were run).

8. **"Demonstrated" mostly means a CV sentence here.** 97 of the 118 *demonstrated* labels rest on CV sentences only (D-048): the status scores measure how well a sentence is read, not whether it is true.
9. **Reading code has its own limits:** section 6b.

### Is the test set big enough? (2026-12-23)

Skills from one CV rise and fall together, so the ranges below resample **students**, not skills (95 %, 10,000 resamples; one saved run of each system).

| | Score | Range |
|---|---|---|
| Status right, agents (17 profiles) | 92 % | 88 to 96 % |
| Status right, rules (17 profiles) | 75 % | 68 to 82 % |
| Agents minus rules, all | +17 points | +10 to +24 |
| Agents minus rules, French (6 profiles) | +32 points | +23 to +39 |
| Agents minus rules, English (11 profiles) | +10 points | +4 to +15 |
| Expected skills found in code, independent set (12 students) | 90 % | 82 to 96 % |
| Demonstrated skills recognised in code, independent set | 59 of 68 | 79 to 94 % |

- **Big enough for the main claim:** on these made-up CVs, the agents judge evidence better than the rules.
- **Not big enough for a score per field or per skill.** Almost every field has one student. The labels cover 140 of the 245 skills in the list, and 89 of those appear once.
- **More data of the same kind would help little.** 50 profiles instead of 17 would narrow the agents' range from about ±4 to ±2 points. The larger doubt isn't in these ranges: one AI author wrote the profiles, the labels, the rules and the prompts.
- **What would help, in this order:** people labelling the same evidence without seeing the current labels (three people and about 100 labels is what tests for replacing human labellers ask for), then at least 10 real students with `eval.people`.

### Does the answer key hold under other labellers? (M18.9)

Other models labelled the 17 profiles again from the same guide, without seeing the key: its 243 skills and 34 that some run had found but the key didn't have. Agreement with the key as it was then:

| Labeller | Labels | Agrees with the key | Cohen's kappa |
|---|---|---|---|
| Claude Opus | 277 | 96 % | 0.95 |
| Claude Sonnet | 277 | 89 % | 0.84 |
| Claude Haiku | 277 | 84 % | 0.77 |
| Gemini 3.8 Flash (4 profiles only, the free quota ran out) | 81 | 95 % | 0.93 |

The scores of section 2 (one saved run each, only skills both systems found) with each labeller's answers as the key:

| Key | Rules | Agents | Lead (95 % range) |
|---|---|---|---|
| The key, before the corrections | 76 % | 92 % | +17 (+10 to +24) |
| The key, corrected | 75 % | 92 % | +17 (+10 to +24) |
| Claude Opus | 75 % | 92 % | +16 (+10 to +23) |
| Claude Sonnet | 70 % | 90 % | +20 (+14 to +26) |
| Claude Haiku | 67 % | 88 % | +20 (+14 to +27) |

- **The agents' lead doesn't depend on who wrote the key.** The three Claude labellers all reject the same answer of the key in 7 of 277 cases, and most of those come from names the labelling sheets left out.
- **Sonnet and Haiku are more generous** than the key: they agree with each other (94 %) more than with it, mostly on calling a broad skill *demonstrated* that the key calls *unverified*.
- **Limits:** three of the four labellers come from the same company as the key's author, and Opus is the same model family, so its high agreement is weak proof.

**Three labels were corrected (M18.10)**, all to *demonstrated*, where all three Claude labellers agreed against the key and the CV describes the work: software engineering for p05 (a developer job), game development for p16 (a 2D game made at a game jam) and debugging for p17 (fixing bugs during an internship). The project's owner approved each one. The other four of the seven were left, because the labelling sheets lacked the names the key relies on ("Splunk" for SIEM, "Socket.IO" for WebSockets). No label was changed to agree with SkillGraph: the corrections lower both systems' scores by about a point.

## 8. Where the raw results are

| File | What |
|---|---|
| `backend/eval/results/runs/multi-<N>.md` / `.json` | Each agent run: every table, plus per-profile results, scored with the key **before** the three corrections of section 7 (so are `final.md` and `recovery.md`) |
| `backend/eval/results/runs/multi-1-faults<rate>-subset.*` | The failure-recovery runs (section 5) |
| `backend/eval/results/final.md` | The summary over all runs (sections 2–4); it also has rows for a single-agent version that was removed (D-041), not discussed here |
| `backend/eval/results/recovery.md` | The failure-recovery table (section 5) |
| `backend/eval/results/code-reading-*.md` | Reading code (section 6b) |
| `backend/eval/results/students-rules.*`, `students-agents.*` | The simulated students, first run (section 6c) |
| `backend/eval/results/students-agents-after-fixes.*` | The same students after the fixes: no longer an independent test |
| `backend/eval/results/relabelling.json` | Every second label beside the key (section 7) |
| `backend/eval/results/matching-*.md` | Earlier matching check on all 57 labelled pairs (M7.3/M7.5, local model only) |
| `backend/eval/scoring.py`, `jobs.py`, `ranking.py`, `recovery.py` | How every number is computed |
