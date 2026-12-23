# Matching Agent prompt

Prompt: `matching_agent.prompt.txt` · Examples: the 5 worked examples of `docs/design/match-explanations.md` §6, as tests in `backend/tests/agents/test_match_examples.py` · Used by: M7.5

## What the agent does
It gets **one posting** and what one profile shows for each skill the posting asks for, and returns a category (`strong` / `partial` / `weak`), each requirement as matched / to strengthen / missing / covered by an alternative, whether the level fits, and a short explanation in the user's language that cites the evidence. The target is `docs/design/match-explanations.md`.

The rules compare first (`backend/app/skills/posting_match.py`, M7.3) (workflow: `backend/app/services/matching_workflow.py`). The agent starts from the rules' groups and adds what the rules can't see: "X or Y" requirements, the level, which requirements actually matter, and the sentences.

## Input (the task's context)
- `posting`: `{"title", "text"}`.
- `requirements`: one item per skill the posting asks for: `skill_id`, `name`, `importance`, `raw_text` (the posting's words), `rules_group`, `status`, `confidence`, `via` (a narrower skill that covers it), and `evidence`: its 3 strongest pieces (`evidence_id`, `type`, `quote`), work before lists before context. Only these ids can be cited (`known_refs`, M5.2).
- In an employer's comparison only, `only_candidate_describes: true` on a demonstrated skill that nothing but the candidate's own words supports, if their consent covers it (D-051). The prompt says how to word it, and `calls_it_shown` (`comparison_guardrails.py`) drops a text that calls it shown.
- `experience_asked`, `qualifications_asked`: the posting's words about years and studies.
- `background`: up to 8 of the CV's lines about studies, work and the summary, for the level.
- The language: the user's (the test profile's in the evaluation).

## Answer
```json
{"skills": [{"skill_id": "python", "group": "matched", "evidence_id": "e2"},
            {"skill_id": "java", "group": "covered_by_alternative", "alternative_id": "python"}],
 "category": "strong", "level_fits": "yes",
 "headline": "...", "explanation": "...", "next_step": "..."}
```

## What the code checks (`backend/app/agents/matching.py`)
The answer model refuses a word from the guidelines' "avoid" list (English and French), a percentage, and text over the length limits (30 / 170 / 40 words), skipping text in quotation marks so a CV's own words never trip it. A refused answer goes back to the model once to be fixed.

Then `check_answer` only lowers, never raises:
- a skill can't go **up** from the rules' group: the agent sees no evidence the rules didn't find;
- `covered_by_alternative` needs another requirement that ends `matched` **and** has the same `raw_text` (the same "X or Y" line);
- a cited evidence id must be one of that requirement's pieces, else the strongest one;
- `strong` needs every required skill matched or covered by an alternative, and a level that isn't `no`; otherwise `partial`.

## Main choices in the prompt
- **Start from the rules' groups, move only down.** The agent's value is reading the posting (alternatives, level, soft requirements such as "communication"), not finding new evidence. The Evidence Agent re-check is where a weak skill can go up.
- **The category is the agent's, within limits.** It may call a pair weaker than the rules do, and `strong` when the rules said `partial` because of an alternative or a soft requirement, but never `strong` with a required skill missing or the level wrong.
- **Status words follow the status** ("shown" / "your CV lists" / "only a hint"), as the guidelines require.
- **One made-up worked example**, in English, so the prompt doesn't copy any evaluation pair.

## Not done yet
No golden examples file and no run through `spikes/prompts/try_prompts.py`. The guideline examples are tested offline with scripted answers; the live run on the 57 labeled pairs is in `backend/eval/results/matching-agents.md` (T-273).
