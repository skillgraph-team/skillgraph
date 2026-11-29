# Checkpoint M6: rules vs agents

Written in M6.6 (2026-11-29). It compares **System A** (the rules) with **System C's profile half** (the Profile Agent finds skills in the CV, the Evidence Agent judges each skill's evidence, the app's rules turn the judgements into status and confidence). Matching isn't in either yet. Both were scored on the same 17 labeled test profiles with the same scoring (`eval/scoring.py`).

- System A: `uv run python -m eval.run --system baseline` → [baseline.md](baseline.md)
- System C, profile half: `LLM_MODE=live uv run python -m eval.run --system agents --only ollama` → [agents.md](agents.md), run once on the laptop GPU with the local `qwen2.5:7b`
- Prompts and tests were not changed for this run.

## Results

### All 17 profiles

| | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| Rules (A) | 95 % | 96 % | 96 % | 76 % | 79 % |
| Agents (C, profile half) | 92 % | 68 % | 78 % | 88 % | 85 % |

The agents' recall is low because **4 of 17 runs failed** (p01, p05, p07, p09, all English) and a failed run returns no profile, so every skill of those profiles counts as missed. That's what a user would get (nothing), but it hides how good the agents are when they finish.

### The 13 profiles where both finished

| | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| Rules (A) | 95 % | 97 % | 96 % | 73 % | 75 % |
| Agents (C) | 92 % | 97 % | 94 % | **88 %** | **86 %** |
| Rules, French CVs (6) | 96 % | 96 % | 96 % | 62 % | 65 % |
| Agents, French CVs (6) | 94 % | 96 % | 95 % | **92 %** | **87 %** |
| Rules, English CVs (7) | 94 % | 97 % | 95 % | 83 % | 84 % |
| Agents, English CVs (7) | 91 % | 97 % | 94 % | 84 % | 84 % |

(Status and confidence accuracy are computed on the skills each system found, weighted by skill count.)

### Cost and time

| | Money | Time per profile | LLM calls | Tokens (in / out) |
|---|---|---|---|---|
| Rules (A) | $0 | under 0.01 s | 0 | 0 |
| Agents (C) | $0 (local model) | 168 s (47–331 s) | 322 for 17 profiles (~19 each) | 656,278 / 56,902 |

Under 3 minutes per profile is acceptable for a background "build profile" run (M5.7), not for anything a user waits for on screen. The same run on Gemini's free tier would use ~19 of its ~20 daily requests on one profile (D-034), so the local model is the realistic option for the evaluation.

## Where the agents help

- **Status, especially in French: +30 points** (62 % → 92 %). This is the weakness found in M4.7 (T-247): French CVs describe work with nouns (« Conception de pipelines… », « Développement d'un module… »), which the rules read as vague mentions. The Evidence Agent reads them as concrete work. The largest gains: p13 47 % → 93 %, p15 53 % → 95 %, p14 60 % → 100 %, p17 71 % → 94 %.
- **Confidence follows status**, +11 points overall.
- In English the two are level (83 % vs 84 %): the rules already handle "Built…", "Developed…".

## Where the agents hurt

- **Reliability: 4 failed runs out of 17**, all English, all after 15–30 calls. A failed Evidence Agent batch is a required step, so one bad batch throws away the whole profile. The eval doesn't record which step failed or why yet.
- **Time and calls:** about 19 calls and 3 minutes per profile, against none.
- **A few more wrong skills** (precision 95 % → 92 %): the Profile Agent adds skills the labels don't have, e.g. `dotnet` again from "U-Net" (p06), `identity-access-management` from Firebase authentication (p08, p12), `api-design` / `rest-api` for API testing (p11).
- **Detection itself doesn't improve:** the agents only add to what the rules find (D-006), and the rules already find 96 %.

## What to change

1. **Don't lose a profile to one failed batch.** When an Evidence Agent batch fails after its retries, keep the rules' judgement for those skills (and say so in the run log) instead of failing the run. This is the biggest gain available: it would bring the four failed profiles back. It changes the M6.4 workflow, so it needs its own slice.
2. **Record why a run failed** in the eval output (failed step, error code), so the next run explains failures instead of only counting them.
3. **Fewer calls:** judge several skills per Evidence Agent call instead of one, which should cut time by several times. Re-check status accuracy afterwards.
4. **Profile Agent false positives:** add the U-Net / Firebase-authentication / API-testing cases as golden examples (`docs/design/prompts/profile_examples.json`), then re-record. Prompts change only by re-recording answers, never by editing tests.
5. **Keep the agents.** They fix the rules' main weakness (status on French CVs) at no money cost. The work to do is reliability and speed, not accuracy.

## Caveats

- One run of one local model; a second run would differ a little (the model isn't fully deterministic). Results with Gemini may differ.
- 17 made-up profiles, labeled by Claude Code (D-036). Detection scores are high partly because the labels and the rules use the same skill list.
- The 13-profile comparison leaves out the 4 profiles where the agents failed. Three of them are among the profiles with the most labeled skills (p01 22, p05 19, p07 18), so they may be harder ones, which would flatter the agents. All four are English.
