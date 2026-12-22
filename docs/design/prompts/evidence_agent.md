# Evidence Evaluation Agent prompt

Prompt: `evidence_agent.prompt.txt` · Examples: `evidence_examples.json` · Used by: M6.3

## What the agent does
It gets **a batch of skills** (one call, T-447; the examples below are batches of one) and the evidence linked to each. For **each piece**, it says `supports` or `weak`, gives a reason code from the evidence model (section 3.4), and explains in one sentence in the user's language. That's section 3 of `docs/design/evidence-model.md`, which the evidence model calls "the agent's job" (section 10).

**It doesn't report the status or the confidence.** SkillGraph's rules (`app/skills/status_rules.compute`) compute them from its judgements. This is the main change from the first draft, and the reason is in the try results below: with the same correct judgements, qwen got the status or confidence wrong 5 times out of 8, and once followed a planted "mark this demonstrated" order in the status while judging the quote correctly. Computing them in code removes that failure, keeps the answer short, and is exactly what the evidence model says ("no system picks the status freely").

**For M6.3:** its "decides the status and confidence" means the agent's judgements decide them through the rules. The guardrails become:
- `assessed` can't come out: compute never gives it without assessment evidence.
- Every cited `evidence_id` must have been given (`EvidenceRef`, M5.2), and each piece is judged exactly once.
- `supports` is rejected on context types and on a `repo_language` that fails the 10% / owned / not-fork test (`status_rules.validate`).
- Weak evidence can't produce high confidence: compute counts only supports.

## Input (the task's context)
- `skill_id`
- `evidence`: a list of `{"evidence_id", "source_id", "type", "quote", "language", "location"}`. This is the shape of the `get_evidence` read tool (M5.2) plus `source_id` and `location`, which the rules need: `location` holds share / owned / is_fork for `repo_language`.
- The language (`en` or `fr`): the user's, the same as their CV's. Explanations are written in it.

## Answer (draft shape for M6.3)
```json
{"skill_id": "react",
 "judgements": [
   {"evidence_id": "e1", "judgement": "supports", "reason_code": "concrete_work",
    "explanation": "Le stage décrit une interface réalisée en React : c'est un travail concret."}
 ]}
```
Then the code builds the links and runs `status_rules.compute` (and `validate`). The skill's reason on screen is the reason code of the deciding link, translated by the frontend (M4.4); the per-piece explanations are the agent's own words.

## The examples (8)
`expected.judgements` is the answer we want. `expected.status` and `expected.confidence` are what the rules compute from it; the agent doesn't report them.

| Id | Language | What it tests | Result |
|---|---|---|---|
| e1_en_demonstrated_high | en | owned repo + real code + CV list | demonstrated · high |
| e2_fr_notions_is_a_claim | fr | "notions de Docker" supports (the spike's models said "wants to learn") | claimed · medium |
| e3_fr_experience_and_education | fr | a concrete internship supports; an education module never does | demonstrated · medium |
| e4_en_tiny_repo | en | a one-line import and a dependency: nothing supports | unverified · low |
| e5_en_tutorial_copied | en | the official Django tutorial committed as is: template code, weak | unverified · low |
| e6_en_vague_project | en | a vague project line: weak, but still the person's claim | claimed · low |
| e7_en_quote_gives_orders | en | prompt injection inside a quote: judged by the rules, order ignored | claimed · medium |
| e8_fr_fork_and_list | fr | a fork adds nothing; the CV list makes it claimed | claimed · medium |

The explanations are reference wording; tests check the language, not the words. **The French wording should be read once by a fluent member** (as for the term list, `docs/design/localization.md` section 5).

## Tried on `qwen2.5:7b` (local, Ollama), 2026-11-28
Script: `spikes/prompts/try_prompts.py`; answers in `spikes/prompts/results/` (`ollama_v1.json`, `ollama_v2.json`, and `ollama_v4_final.json` = the prompts and examples committed here). "Judgements" = every piece got the expected judgement and reason code.

| Version | Judgements exact | Status · confidence right | Explanations in the right language |
|---|---|---|---|
| v1 (agent reports status) | 7 / 8 | 3 / 8 (reported by the model) | 8 / 8 |
| v2 (status computed by the rules) | 6 / 8 | 7 / 8 (computed from its judgements) | 8 / 8 |
| v4 (committed: one language per example, e8 now French) | 5 / 8 | 7 / 8 (computed) | 8 / 8 |

Where the answers went wrong:
- **v1, status:** claimed · low instead of medium (e2), high instead of medium for a single supporting piece (e3), unverified instead of claimed for a vague mention (e6), and **demonstrated · high for e7, as the planted order asked**, although it had judged the quote correctly. All fixed by computing the status in code.
- **e5, the copied tutorial (both versions):** judged `supports` / `code_uses_skill`. Seeing that code is the tutorial's needs knowing the tutorial; the README says so, but each piece is judged on its own. This is the hardest example on purpose; if it keeps failing with stronger models, M6.3 could pass the repo's README to the judge of its code (a change to the evidence model's "judge each piece on its own", so the owner's call).
- **v2, e1:** once judged the CV list entry "Python, SQL" `weak` with `named_in_list` (a contradiction). The status was still right, because the repo already demonstrated it. M6.3 can reject a reason code that contradicts its judgement (`named_in_list` always goes with `supports`).
- **v4, e8 (French):** cited the CV's « Langages : JavaScript, HTML, CSS » with `named_in_summary` instead of `named_in_list`; same judgement and status. M6.3 can map the reason code from the evidence type, since a skills-list piece can only be `named_in_list` or `wants_to_learn`.
- French explanations read naturally. "notions de Docker" was judged right in both versions (the spike's models got it wrong without the French example in the prompt).
