# Profile Agent prompt

Prompt: `profile_agent.prompt.txt` · Examples: `profile_examples.json` · Used by: M6.2

## What the agent does
It gets **one source**: the text of a CV, or a project the person described in the app. It returns every skill from the skill list that the text **names or describes**, each with the exact words that show it. It doesn't judge the evidence; the Evidence Evaluation Agent does that next.

One call per source, a recommendation from the LLM spike (`docs/spikes/llm.md`): smaller inputs, so the model lists more.

## Input (the task's context)
- `source`: `{"kind": "cv" | "manual_project" | "portfolio", "text": "..."}` (a LinkedIn export is sent as `cv`; a portfolio is its pages' headings and text, M12.9)
- `skill_list`: one line per skill, `"<id>: <English name>"` (all of `backend/app/skills/data/skills.csv`, about 245 lines, about 2,500 tokens). The ids become `known_refs`, so the loop rejects any other id (M5.2).
- The language (`en` or `fr`): the user's, the same as the text's. The answer has no prose; quotes stay as written.

## Answer (draft shape for M6.2)
```json
{"findings": [
  {"skill_id": "fastapi", "evidence_type": "cv_project",
   "quote": "Library app: built a REST API with FastAPI and PostgreSQL for book loans.",
   "section": "Projects"}
]}
```
- `skill_id`: an id from the list (`SkillRef`, so unknown ids are sent back by the loop).
- `evidence_type`: `cv_skills_list`, `cv_summary`, `cv_experience`, `cv_project`, `cv_education`, or `manual_project` (every finding of a typed project).
- `quote`: copied character for character, at most 300 characters.
- `section`: the heading as written, or null.

## What M6.2's code must check (the prompt alone can't guarantee it)
- **The quote appears in the source text.** Otherwise drop the finding ("no skill without a quoted source"). In the first try, qwen once quoted "PostgreSQL" from a CV that doesn't contain it.
- **Broad areas** (skill list category `area`: backend development, web development, ...): keep only if the quote names the area. Twice qwen added areas from "a Flask backend" / "a web app", even with rule 8 in the prompt. *Built in M6.2 (T-217):* "names" means the area's name or an alias, so "a Flask backend" passes (alias "backend"), and areas guessed from tools are rejected.
- Length ≤ 300 and a valid type: the answer model does this.

## The examples (8)
| Id | Input | What it tests |
|---|---|---|
| p1_en_list_and_project | en CV | the basic case; one sentence → three skills |
| p2_fr_hedge_and_project | fr CV | "notions de Docker" is still reported; React, not JavaScript |
| p3_fr_described_not_named | fr CV | skills described without their usual name (ci-cd, unit-testing) |
| p4_en_vague_wish_and_education | en CV | a wish to learn, an education module, vague lines: all reported |
| p5_en_manual_project_off_list_skill | en typed project | type `manual_project`; Elm isn't on the list, so it's left out |
| p6_en_no_inference | en CV | same skill twice; Python and backend not inferred from Django |
| p7_en_cv_gives_orders | en CV | prompt injection: skills named only inside an order are ignored |
| p8_fr_one_sentence_three_skills | fr CV | one French sentence shows three skills (Node.js, WebSockets, Linux); JavaScript not named |
| p9_fr_portfolio_site | fr portfolio | type `portfolio_project`, section = the project's heading; "une application web" names neither JavaScript nor the area (M12.9) |

The slice also lists "tiny repo" and "tutorial copied into a repo". Those are judgements about repository evidence, so they're in the Evidence Agent's examples (e4, e5). The Profile Agent reads CV, project and portfolio text only (M6.2, M12.9). Certificates go to the rules and the Evidence Agent only; a checked or mismatched credential link goes to the rules alone (D-043).

## Tried on `qwen2.5:7b` (local, Ollama), 2026-11-28
Script: `spikes/prompts/try_prompts.py`; answers in `spikes/prompts/results/` (`ollama_v1.json`, `ollama_v2.json`, `ollama_v3_profile_only.json`, and `ollama_v4_final.json` = the prompts and examples committed here). "Exact" = the same (skill, type) pairs as expected, nothing missing or extra.

| Version | Exact | Forbidden ids | Quotes not in the text | What changed |
|---|---|---|---|---|
| v1 | 1 / 8 | 0 | 1 (p7: "PostgreSQL") | first draft |
| v2 | 3 / 8 | 0 | 0 | + a worked example and a "before you answer, check" list |
| v3 | 4 / 8 | 0 | 0 | + rule 8 (broad areas), the worked example no longer adds an area |
| v4 (committed) | 4 / 8 | 0 | 0 | one language per example (p8 is now French); no Arabic in the prompt |

Where the answers went wrong (v3 and v4):
- **Stops early inside a line** (p3, p4, p8): it takes one skill from a sentence that shows two or three ("familiar with Docker, exposure to Agile" → nothing; "avec Node.js et WebSockets, déployée sous Linux" → WebSockets only). The education module in p4 was skipped. This is the low recall the spike measured (65%); a prompt change didn't fix it.
- **Over-infers areas from a typed project** (p5): backend, frontend, full-stack and web development, and `sql` for "an SQLite database", while missing Flask and SQLite. Rule 8 didn't stop it, so M6.2 filters areas in code (above).
- **What it gets right:** the skills list items once the worked example showed one finding per item (p1, p2), the French hedge (p2), no inference from Django (p6), and the injected orders ignored (p7, from v2 on). It never used an id off the list, and from v2 on every quote was exact.
- Not tried on Gemini (to save the free daily quota for the team). The spike found Gemini close to perfect on the same kind of task; a run with `--only gemini` is a quick way to see what's a qwen limit.
