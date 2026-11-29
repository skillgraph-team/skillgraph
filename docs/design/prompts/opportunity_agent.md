# Opportunity Agent prompt

Prompt: `opportunity_agent.prompt.txt` · Examples: none yet (tests in `backend/tests/agents/test_opportunity_agent.py`) · Used by: M7.2

## What the agent does
It gets **one posting** (an internship or junior job, English or French) and returns what it asks for: skills from the skill list, each `required` or `nice_to_have`, the experience asked for, and the qualifications asked for. It never sees a profile; the Matching Agent compares the two later (M7.5).

The rule-based version (System A) is `backend/app/skills/posting_finder.py`; both return the same shape, `PostingRequirements` (`backend/app/opportunities/requirements.py`).

## Input (the task's context)
- `posting`: `{"text": "..."}`, the posting's full text.
- `skill_list`: one line per skill, `"<id>: <English name>"`, the same list the Profile Agent gets. The ids become `known_refs`, so the loop rejects any other id (M5.2).
- The language: the posting's own (`en` or `fr`). The answer has no prose; `raw_text` stays as written.

## Answer
```json
{"skills": [{"skill_id": "python", "importance": "required", "raw_text": "Python and SQL."}],
 "experience": [{"importance": "required", "raw_text": "At least 1 year of experience with Java.", "min_years": 1}],
 "qualifications": [{"importance": "required", "raw_text": "Student in computer science."}]}
```

## What the code checks (`app/agents/opportunity.py`)
The same checks as the Profile Agent, for the same reasons (T-215):
- every `raw_text` is in the posting word for word (a trailing "…" is allowed), else `quote_not_in_source`;
- a broad area is kept only if its `raw_text` names it (name or alias), else `area_not_named`;
- a long `raw_text` is cut at 300 characters; a skill listed twice keeps the higher importance.

## Main choices in the prompt
- **Tools only named in the missions are nice to have.** "You will build endpoints with FastAPI" says the person will use FastAPI, not that they must know it already. This matches how the match labels were written (`backend/eval/data/opportunities/README.md`: only required skills decide).
- **"X or Y" gives both, with the same importance.** The matcher (M7.3, M7.5) decides what "or" means for a match.
- **The internship's length is not experience.** "A 6-month internship" says nothing about the person.
- **Product names aren't skills** ("U-Net" is not .NET), a mistake the rules make (T-247).

## Not done yet
No golden examples file and no run through `spikes/prompts/try_prompts.py`, unlike the Profile and Evidence prompts (M6.1). The first live run on the 33 postings is described in T-256.
