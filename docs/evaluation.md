# Evaluation: rules, one agent, several agents

> **Since D-041 (2026-12-06), SkillGraph has no single-agent system.** This write-up is kept as the record of the evaluation as it was run; its System B numbers come from runs made before System B was removed. New runs cover the rules and the multi-agent system only.

_M9.4. Written 2026-12-05 from the runs in `backend/eval/results/runs/` (M9.2) and the failure-recovery runs (M9.3). Every number below comes from `backend/eval/results/final.md` or `recovery.md`, unless it says otherwise._

## The question and the short answer

The project asked whether SkillGraph's **multi-agent design** gives "measurable benefits compared with a conventional single-agent or non-agentic implementation" (PROJECT_REPORT.md, objective 5). We built three systems that do the same jobs and ran them on the same test data:

- **System A (rules):** no AI. It finds skills by name and judges evidence with fixed rules.
- **System B (one agent):** one AI call per posting does all the matching work in a single answer (D-037).
- **System C (multi-agent):** an orchestrator hands the work to five specialised agents (Profile, Evidence, Opportunity, Matching, Development), with retries and checks between them.

**Short answer:**

1. **Judging evidence is where the AI clearly helps.** System C gets a skill's status right 89 % of the time, against 76 % for the rules. On French CVs the gap is much larger: 92 % against 62 %. It finds about the same skills as the rules (F1 94 % against 96 %).
2. **Matching is where the multi-agent design did not pay off.** On matching, the single agent was at least as good as the multi-agent system (precision@1 100 % against 96 %), with half the AI calls and less than a third of the time per posting. Splitting the matching work into four agents bought no accuracy on our data.
3. **Recovering from failures:** see [section 5](#5-recovering-from-failures-m93).
4. **Everything cost $0** (free models), and every run of every system finished.

The rest of this page shows the numbers, what each one means, and the limits that make them weaker than they look (section 7: please read it before quoting a number).

## 1. How we measured

### The test data

- **17 made-up student profiles** (`backend/eval/data/profiles/`): 11 with English CVs and 6 with French CVs. They differ in level (second-year student to recent graduate), field (backend, data science, mobile, DevOps, security, embedded, games…) and evidence: 4 have only a CV, 10 also have some GitHub, 3 have a rich GitHub.
- **243 labelled skills**: for each profile, each skill it really has, with the correct status (claimed / demonstrated / unverified) and confidence, and a one-line reason. These are the "correct answers" for skill finding.
- **33 internship postings** (`backend/eval/data/opportunities/postings.json`), and **57 labelled profile × posting pairs** (relevant or not, with a reason): 3 or 4 per profile.
- **No Arabic CVs or postings.** Arabic is an interface language only (D-030), so every "by language" table has English and French rows only.

### The two jobs

- **Skills found (the profile job):** read the CV and GitHub, list the skills, and give each one a status and confidence. Systems A and C do this. System B has no profile step of its own: in the app it uses System C's profile, so B has no numbers here (D-038).
- **Find internships (the matching job):** rank each profile's labelled postings and call each one `strong`, `partial` or `weak`. All three systems start from the **same profile** (the rules' one) so the matching numbers compare the matching work alone (D-038).

### The numbers

| Number | What it means |
|---|---|
| Precision / recall / F1 | Of the skills a system lists, the share that are correct (precision); of the correct skills, the share it lists (recall); F1 balances the two. |
| Status accuracy | Of the correct skills it found, the share with the right status (claimed, demonstrated, unverified). |
| Confidence accuracy | The same for the confidence (low, medium, high). |
| Precision@1, @2 | Of the 1 (or 2) postings it ranks first, the share labelled relevant. |
| Strong precision | Of the postings it calls `strong`, the share labelled relevant. |
| Completion rate | Jobs that ended with a result. |
| Failure rate | AI steps that still failed after their retries (the rules then fill in the gap). |
| Coordination overhead | For each posting matched: AI steps, AI calls, tokens and seconds. |

### The runs

Each system ran **3 times** over all 17 profiles. The AI systems used **Gemini 3.5 Flash-Lite**, falling back to a **local qwen2.5:7b** model (through Ollama) when Gemini's free daily quota ran out (D-034). Each cell in the tables is the mean over the 3 runs, then ± the standard deviation, then the lowest and highest run. System A gives the same answer every time, so its spread is 0.

To reproduce: `cd backend && uv run python -m eval.run --system <baseline|single|multi> --run <N>` (the AI systems need `LLM_MODE=live`), then `uv run python -m eval.summary`.

## 2. Skills found (the profile job)

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| A (rules) | 95 % | 96 % | **96 %** | 76 % | 79 % |
| C (multi-agent) | 91 % ± 0 | 97 % ± 1 | 94 % ± 0 | **89 % ± 1** (87–89) | **88 % ± 0** (87–88) |

By CV language:

| System | Language | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|
| A (rules) | English | 95 % | 83 % | 85 % |
| C (multi-agent) | English | 94 % ± 0 | 87 % ± 2 | 86 % ± 1 |
| A (rules) | French | 96 % | 62 % | 65 % |
| C (multi-agent) | French | 94 % ± 1 | **92 % ± 0** | **90 % ± 2** |

```mermaid
xychart-beta
    title "Status accuracy on French CVs (%)"
    x-axis ["A: rules", "C: multi-agent"]
    y-axis "Skills with the right status (%)" 0 --> 100
    bar [62, 92]
```

```mermaid
xychart-beta
    title "Status accuracy on English CVs (%)"
    x-axis ["A: rules", "C: multi-agent"]
    y-axis "Skills with the right status (%)" 0 --> 100
    bar [83, 87]
```

**What it means:**

- **Finding skills is not the hard part.** The rules already find 96 % of the labelled skills, because the skill list has the names and aliases people write. The agents find slightly more (recall 97 %) but also list a few extra skills the labels don't have (precision 91 %), so their F1 is 2 points lower.
- **Judging the evidence is the hard part, and the AI does it much better.** Telling "Python, listed in the skills section" (claimed) from "built an API in Python, in their own repository" (demonstrated) needs reading, not keyword matching. The Evidence Agent gets 13 more points of skills right overall.
- **The gain is largest in French.** The rules' patterns for "what counts as concrete work" were written mostly from English examples, and they get only 62 % of French statuses right. The agents read both languages equally well (92 % French, 87 % English).
- **The runs agree with each other.** C's spread is 0–2 points from run to run, so these differences aren't luck.
- **What this does not show:** whether *several* agents are needed for this. Only C has a profile job, so this compares AI with rules, not multi-agent with single-agent (section 7).

## 3. Matching (the "Find internships" job)

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| A (rules) | 94 % | 88 % | 100 % |
| B (one agent) | **100 % ± 0** | **88 % ± 0** | 98 % ± 4 (94–100) |
| C (multi-agent) | 96 % ± 3 (94–100) | 84 % ± 2 (82–85) | 94 % ± 5 (90–100) |

By CV language:

| System | Language | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|---|
| A (rules) | English | 100 % | 91 % | 100 % |
| B (one agent) | English | 100 % ± 0 | 91 % ± 0 | 100 % ± 0 |
| C (multi-agent) | English | 100 % ± 0 | 88 % ± 3 | 95 % ± 4 |
| A (rules) | French | 83 % | 83 % | 100 % |
| B (one agent) | French | 100 % ± 0 | 83 % ± 0 | 95 % ± 8 |
| C (multi-agent) | French | 89 % ± 10 (83–100) | 78 % ± 5 | 92 % ± 7 |

```mermaid
xychart-beta
    title "Matching: precision@1, mean of 3 runs (%)"
    x-axis ["A: rules", "B: one agent", "C: multi-agent"]
    y-axis "Top posting relevant (%)" 0 --> 100
    bar [94, 100, 96]
```

```mermaid
xychart-beta
    title "Matching: precision@2, mean of 3 runs (%)"
    x-axis ["A: rules", "B: one agent", "C: multi-agent"]
    y-axis "Top two postings relevant (%)" 0 --> 100
    bar [88, 88, 84]
```

**What it means:**

- **All three systems are good at this, and the differences are small.** Each run ranks 17 profiles, so one profile moving changes precision@1 by 6 points. The whole difference between B (100 %) and C (96 %) is less than one profile per run on average.
- **The single agent was the most accurate,** and it was the most consistent: the same scores in all 3 runs. The rules ranked a not-quite-right posting first for one French profile, every time (p17). Both AI systems fixed p17 in every run, but C then ranked a wrong posting first for another French profile (p14) in 2 runs out of 3. That one profile is C's whole precision@1 gap.
- **The multi-agent system calls more postings `strong`.** That's more helpful to a student, but slightly less precise (94 % against B's 98 %). It called 21–23 postings `strong` per run, against 15–16 for B and 12 for the rules.
- **Part of C's gap comes from the model, not the design.** When Gemini's daily quota ran out, the runs switched to the smaller local model, and that hit C far more than B: across both jobs a C run makes about 7 times more calls than a B run, so it hit the quota first. 46–76 % of C's calls were answered by the local model, against 0–2 % of B's. On the profiles C ran entirely on Gemini (18 profile-runs), C tied B on precision@1 (100 % both) and precision@2 (86 % both), and called twice as many postings `strong` (30 against 16) at about the same precision (93 % against 94 %). These are small, non-random groups (the profiles each run reached before the quota ran out), so treat this as a hint, not a result. (How it was computed: each run's JSON says which models answered each profile, in `answered_by.profiles`. The profile-runs with no `ollama` entry were pooled, and the hits and strong calls summed over them, for C, and for A and B on the same profile-runs.)

## 4. Cost, time and coordination overhead

| System | Completion | Failure rate | Seconds a profile | AI calls a profile | Tokens a profile |
|---|---|---|---|---|---|
| A (rules) | 100 % | – | 0 | 0 | 0 |
| B (one agent) | 100 % | 0 % | 32 ± 11 | 4 ± 0 | 66,593 ± 6,196 |
| C (multi-agent) | 100 % | 5 % ± 1 | 247 ± 40 | 31 ± 2 | 80,978 ± 4,682 |

C's "a profile" numbers include both jobs (profile and matching); B does only the matching job. So the fair like-for-like comparison is the matching job alone, per posting matched:

| System | AI steps | AI calls | Tokens | Seconds |
|---|---|---|---|---|
| B (one agent) | 1 | 2 | 22,198 | 11 |
| C (multi-agent) | 3 | 4 | 13,745 | 38 |
| **C minus B** | +2 | +2.5 | **−8,453** | +27 |

```mermaid
xychart-beta
    title "Seconds per posting matched (matching job)"
    x-axis ["B: one agent", "C: multi-agent"]
    y-axis "Seconds" 0 --> 45
    bar [11, 38]
```

**What it means:**

- **The coordination overhead is real, and it is time.** For each posting, C makes 3 agent steps and 4 AI calls where B makes one. Each step waits for the one before it, so C takes about 3.5 times as long per posting.
- **C uses fewer tokens per posting.** Each specialist gets only the part of the information it needs, while B's single call carries everything (all four agents' instructions and data). On a paid model, per-token pricing would make C's matching cheaper per posting even though it is slower. With free models, the only cost is time.
- **Failure rate 5 % for C:** about 1 agent step in 20 still failed after its retries. The rules filled in each one, so no job was lost (completion 100 %). B's single step per posting never failed after retries.
- **Money: $0 for every run** (free tiers and a local model, D-034).

## 5. Recovering from failures (M9.3)

_Pending: the fault runs (System B and C at 10 % and 30 % of calls failing, on 6 profiles) are waiting for Gemini's daily quota and carry on automatically each day. This section and the short answer's point 3 are filled in from `backend/eval/results/recovery.md` when they finish._

## 6. Where the multi-agent design paid off, and where it didn't

**Paid off:**

- **Evidence judgement**, the core of an "evidence-based" profile: 13 points more statuses right than the rules overall, 30 points more on French CVs. The checks between agents (for example, the Evidence Agent re-checking the weakest required skills before the Matching Agent explains a match) and the specialised prompts make the AI's judgement inspectable: every status comes with the evidence it relied on and a reason.
- **No lost work.** When an agent step failed, the orchestrator retried it and then fell back to the rules for that step only. Every job finished in every run.
- **Fewer tokens per posting** than one big call.

**Didn't pay off:**

- **Matching accuracy.** One well-instructed agent call matched postings as well as four agents, or slightly better, on our data. Splitting the work added hand-offs (and chances for a smaller model to go wrong) without adding accuracy.
- **Speed.** About 3.5 times slower per posting, and about 4 minutes per profile for both jobs. That's acceptable for a background report, but not for an instant answer.
- **Sensitivity to the model.** More calls means hitting free-tier limits sooner and depending more on the fallback model. That's where most of C's lost matching points came from.

**Honest conclusion:** on this data, the measurable benefit of the AI is in **judging evidence** (against the rules), and the measurable cost of the **multi-agent** design is **time**. Whether several agents beat one agent for the profile job itself is untested (section 7). For matching, a single agent would have been the simpler and equally good choice.

## 7. Limitations: read before quoting a number

1. **One author wrote the rules, the prompts and the labels.** Claude Code wrote System A's rules, the agents' prompts and the correct answers (D-036), following the same evidence model. The labels therefore share that author's reading, which favours the rules. System A's high skill-finding score (96 %) partly reflects this. There was no second labeller and no agreement rate.
2. **Small, made-up data.** 17 profiles, 243 skills, 57 labelled pairs, 3–4 postings per profile. One profile is 6 points of precision@1. Real CVs are messier than ours.
3. **Mixed models.** The AI runs fell back from Gemini to a smaller local model when the free quota ran out, and that hit C (46–76 % of calls) far more than B (0–2 %). D-034 meant eval runs to use a single model; the quota made that impractical, so this comparison mixes the design with the model. Section 3 shows the effect on matching.
4. **No single-agent profile job.** System B only matches (D-037, D-038), so the profile-job gains are "AI against rules", not "several agents against one".
5. **Matching starts from the rules' profile** for every system (D-038). The numbers don't show how mistakes in C's own profile would carry into its matches in the app.
6. **Coarse ranking numbers.** Ranking 3–4 postings per profile only tells you so much; precision@3 is the same for every system that finishes, so it isn't reported.
7. **Not measured here:** the quality of the written explanations and next steps (judged by hand in M7.4 and M8, not scored), Arabic CVs (none, D-030), and paid models (the code is model-agnostic; only free ones were run).

## 8. Where the raw results are

| File | What |
|---|---|
| `backend/eval/results/runs/<system>-<N>.md` / `.json` | Each run: every table, plus per-profile results |
| `backend/eval/results/final.md` | The summary over all runs (section 2–4 tables) |
| `backend/eval/results/recovery.md` | The failure-recovery table (section 5) |
| `backend/eval/results/matching-*.md` | Earlier matching check on all 57 labelled pairs (M7.3/M7.5, local model only) |
| `backend/eval/scoring.py`, `jobs.py`, `ranking.py` | How every number is computed |
