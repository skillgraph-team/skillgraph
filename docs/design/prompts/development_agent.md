# Development Agent prompt

Prompt: `development_agent.prompt.txt` · Examples: none yet (tests in `backend/tests/agents/test_development_agent.py`) · Used by: M8.2

## What the agent does
It gets the gaps of one match (`backend/app/skills/gaps.py`, M8.1), most important first, and returns one recommendation per gap: a small **project idea** that would prove the skill, **how to show** it once done, and one to three **resources** chosen from SkillGraph's checked list (`backend/app/skills/data/resources.csv`, M4.8). It writes in the user's language.

## Input (the task's context)
- `posting`: `{"title"}`.
- `gaps`: at most 5, required first. Each: `skill_id`, `name`, `priority`, `importance`, `kind` (`missing` / `weak`), `raw_text` (the posting's words), `status` and `evidence_quote` for a weak gap, and `resources`: up to 4 candidates (`resource_id` such as `r12`, `title`, `type`, `language`), free ones and the user's language first. **No links**: the agent never sees a URL.

## Answer
```json
{"recommendations": [{"skill_id": "docker",
  "project_idea": "Containerise one of your projects: ...",
  "how_to_show": "Push the Dockerfile to the project's public repository ...",
  "resource_ids": ["r10", "r11"]}]}
```

## What the code checks (`backend/app/agents/development.py`)
- **The link guardrail:** the text is refused if it contains a link, a web address or a domain name; the LLM client sends it back once to be fixed. A resource id that isn't one of *that gap's* candidates is dropped. The title and URL in the result are copied from the resources list, never from the agent.
- **Every recommendation names its gap:** a skill id that isn't a gap is sent back by the loop (M5.2). A gap the agent left out gets the rules' recommendation (its resources, no sentences, `written_by: "rules"`), so every required gap has a next step.
- The guidelines' words to avoid (no promise of being hired) and length limits (60 / 40 words).

## Main choices in the prompt
- **Ids, not links.** Choosing from ids is how "links only from the resources list" is guaranteed rather than hoped for.
- **Concrete and sized for a student:** what to build, with what, in days or weeks; how to make it visible (a public repository, a CV line).
- **A weak gap builds on what's there:** the prompt asks how to turn a claim or a hint into shown work.

## Tried live
On `qwen2.5:7b` for the near-miss pair (p08 × o11), in English and French: concrete projects for iOS, SwiftUI and Swift, in the right language, links only from the list. It skipped the two nice-to-have gaps, which got the rules' resources. One English attempt out of three gave an invalid answer (the orchestrator retries those). See T-285.
