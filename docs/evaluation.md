# Evaluation: how well SkillGraph's agents work

_M9.4. Written 2026-12-13 from the runs in `backend/eval/results/runs/` (M9.2) and the failure-recovery runs (M9.3). Every number below comes from `backend/eval/results/final.md` or `recovery.md`, unless it says otherwise._

## The short answer

SkillGraph does its analysis with a **multi-agent system**: an orchestrator hands the work to five specialised agents (Profile, Evidence, Opportunity, Matching, Development), with retries and checks between them. **Fixed rules** (no AI) give the quick first pass and take over any step an agent can't finish. This page measures the agents against the correct answers, with the rules as the baseline, because the rules are what a student gets without the agents.

1. **The agents judge evidence much better than the rules.** They give a skill the right status (claimed / demonstrated / unverified) 89 % of the time, against 76 % for the rules; on French CVs 92 % against 62 %. They find about the same skills (F1 94 % against 96 %).
2. **Matching is good with or without the agents.** The agents rank a relevant internship first 96 % of the time, the rules 94 %. The agents call more postings a `strong` match, at slightly lower precision.
3. **Failures don't lose work, up to a point.** With 10 % of AI calls failing on purpose, every job still finished. With 30 %, 11 of 12 jobs finished; the one that didn't (a profile job) saved nothing, so the student kept the rules' profile.
4. **The cost is time.** About 4 minutes a profile for both jobs, and 38 seconds per internship matched. Money: $0 (free models).

Section 6 says where the agents paid off and where they didn't; section 7 lists the limits (please read it before quoting a number).

## 1. How we measured

### The test data

- **17 made-up student profiles** (`backend/eval/data/profiles/`): 11 with English CVs and 6 with French CVs. They differ in level (second-year student to recent graduate), field (backend, data science, mobile, DevOps, security, embedded, games…) and evidence: 4 have only a CV, 10 also have some GitHub, 3 have a rich GitHub.
- **243 labelled skills**: for each profile, each skill it really has, with the correct status and confidence, and a one-line reason. These are the "correct answers" for skill finding.
- **33 internship postings** (`backend/eval/data/opportunities/postings.json`), and **57 labelled profile × posting pairs** (relevant or not, with a reason): 3 or 4 per profile.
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
| Rules (baseline) | 95 % | 96 % | **96 %** | 76 % | 79 % |
| Agents | 91 % ± 0 | 97 % ± 1 | 94 % ± 0 | **89 % ± 1** (87–89) | **88 % ± 0** (87–88) |

By CV language:

| | Language | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|
| Rules | English | 95 % | 83 % | 85 % |
| Agents | English | 94 % ± 0 | 87 % ± 2 | 86 % ± 1 |
| Rules | French | 96 % | 62 % | 65 % |
| Agents | French | 94 % ± 1 | **92 % ± 0** | **90 % ± 2** |

```mermaid
xychart-beta
    title "Skills with the right status (%)"
    x-axis ["Rules: English", "Agents: English", "Rules: French", "Agents: French"]
    y-axis "Right status (%)" 0 --> 100
    bar [83, 87, 62, 92]
```

**What it means:**

- **Finding skills is not the hard part.** The rules already find 96 % of the labelled skills, because the skill list has the names and aliases people write. The agents find slightly more (recall 97 %) but also list a few skills the labels don't have (precision 91 %), so their F1 is 2 points lower.
- **Judging the evidence is the hard part, and the agents do it much better.** Telling "Python, listed in the skills section" (claimed) from "built an API in Python, in their own repository" (demonstrated) needs reading, not keyword matching. The Evidence Agent gets 13 points more statuses right overall.
- **The gain is largest in French.** The rules' patterns for "what counts as concrete work" were written mostly from English examples and get only 62 % of French statuses right. The agents read both languages about equally well (92 % French, 87 % English).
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

- **The cost is time.** Each agent step waits for the one before it, so a profile takes about 4 minutes for both jobs. That's fine for a background analysis the student comes back to (which is how the app runs it: the rules build the profile as soon as the CV is uploaded, and the agents' run replaces it when it finishes), but not for an instant answer.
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
- **At 30 %, one job was lost.** p14 has 7 skills, so its evidence is judged in a single Evidence Agent batch, and that batch failed all its attempts. A failed batch normally falls back to the rules for its skills, but when *every* batch fails the agents have judged nothing, so the run ends `failed` and **saves nothing** (by design, `build_profile_workflow.py` step 4): in the app, the student keeps the rules' profile from the upload and can run the analysis again. Every other failed step was filled in by the rules (a failed Profile Agent step keeps the rules' findings for that source), so those jobs finished.
- **The F1 drop is that one lost job.** At 30 %, p14 scored 0 (7 skills missed); the other 5 profiles found every labelled skill, and their F1 alone is 94 %, the same as without failures.
- **Matching held up:** precision@1 100 % in both fault runs. Don't read that as "failures help": see the next point.
- **Read the rows with care (T-418).** The normal runs had 45–75 % of calls answered by the local model; the fault runs were almost all Gemini (10 %: 19 of 213 calls local; 30 %: none). So the fault runs' quality and speed partly reflect the better, faster model, and *seconds a profile* isn't comparable across rows (left out of the table; it's in `recovery.md`). And each failure rate is **one run**, so a single unlucky step moves a row.

## 6. Where the agents paid off, and where they didn't

**Paid off:**

- **Evidence judgement**, the core of an evidence-based profile: 13 points more statuses right than the rules overall, 30 points more on French CVs. Every status comes with the evidence it relied on and a reason, so a student (or recruiter) can check it.
- **No lost work in normal use.** A step that fails is retried, and an optional step then falls back to the rules for that step only. Every job finished in all normal runs, and at 10 % forced failures.
- **More, explained matches.** About twice as many `strong` matches, each with an explanation and gaps, at 94 % precision.

**Didn't pay off:**

- **Skill finding.** The rules already find 96 % of skills; the agents find a few extra that the labels don't have, for an F1 2 points lower.
- **Matching accuracy.** On ranking, the agents were about as good as the rules (precision@1 96 % against 94 %, precision@2 84 % against 88 %).
- **Speed.** About 4 minutes a profile. The app softens this: the rules' profile is there from the upload, and the agents run in the background.
- **Sensitivity to the model.** Many calls means hitting free-tier limits sooner and depending more on the fallback model, which is where most of the agents' matching misses came from.
- **A profile whose every Evidence batch fails loses the run.** A small profile has a single batch, so at high failure rates one unlucky batch ends the analysis with nothing new saved (the rules' profile stays).

**Conclusion:** on this data, the agents' measurable value is in **judging evidence** and **explaining matches**; their cost is **time** and dependence on the model's availability. The rules remain a strong, instant first pass and a safe fallback.

### New sources (M12.9)

A separate small check (`python -m eval.new_sources`, results `eval/results/new-sources-*.{json,md}`) runs certificates (checked, mismatched and unchecked links), a French portfolio site and a LinkedIn export through the rules and the agents (Gemini 3.5 Flash-Lite, 22 calls, 106 s). Three made-up profiles, 15 expected skills: **both found all 15, none of the forbidden ones, and both gave the checked AWS certificate claimed · high and the mismatched one unverified · low** (D-043). Where they differ is judgement: on the portfolio, the agents called React and MongoDB *demonstrated* ("une application web en React qui affiche…") where the rules said *unverified*; on the LinkedIn export, the agents called the Excel certification *claimed* where the rules said *unverified*. Too small to rank anything; it shows the new sources work end to end in both.

## 7. Limitations: read before quoting a number

1. **One author wrote the rules, the prompts and the labels.** Claude Code wrote the rules, the agents' prompts and the correct answers (D-036), from the same evidence model. The labels therefore share that author's reading, which favours the rules; their high skill-finding score (96 %) partly reflects this. There was no second labeller and no agreement rate.
2. **Small, made-up data.** 17 profiles, 243 skills, 57 labelled pairs, 3–4 postings per profile. One profile is 6 points of precision@1. Real CVs are messier.
3. **Mixed models.** The agents' runs fell back from Gemini to a smaller local model when the free quota ran out (46–76 % of calls in the normal runs, almost none in the fault runs). D-034 meant eval runs to use one model; the quota made that impractical, so the results mix the design with the model.
4. **One run per failure rate** in section 5, on 6 profiles.
5. **Matching starts from the rules' profile** (D-038). The numbers don't show how mistakes in the agents' own profile would carry into their matches in the app.
6. **Coarse ranking numbers.** Ranking 3–4 postings per profile only tells you so much; precision@3 is the same for any run that finishes, so it isn't reported.
7. **Not measured here:** the quality of the written explanations and next steps (judged by hand in M7.4 and M8, not scored), Arabic CVs (none, D-030), and paid models (the code is model-agnostic; only free ones were run).

## 8. Where the raw results are

| File | What |
|---|---|
| `backend/eval/results/runs/multi-<N>.md` / `.json` | Each agent run: every table, plus per-profile results |
| `backend/eval/results/runs/multi-1-faults<rate>-subset.*` | The failure-recovery runs (section 5) |
| `backend/eval/results/final.md` | The summary over all runs (sections 2–4); it also has rows for a single-agent version that was removed (D-041), not discussed here |
| `backend/eval/results/recovery.md` | The failure-recovery table (section 5) |
| `backend/eval/results/matching-*.md` | Earlier matching check on all 57 labelled pairs (M7.3/M7.5, local model only) |
| `backend/eval/scoring.py`, `jobs.py`, `ranking.py`, `recovery.py` | How every number is computed |
