# The multi-agent system

_M10.5. How SkillGraph's agents are designed and how they work together. The rest of the system: [architecture.md](architecture.md). How well it works: [evaluation.md](evaluation.md)._

SkillGraph uses a small multi-agent system with a **custom agent loop (no framework)**. Each agent does one narrow job, the **orchestrator** runs them in order and passes results along, and the **fixed rules** (`app/skills`) are both the instant first pass and the fallback when an agent fails. There is no single-agent version (D-041).

## The agents

| Agent | Job | Answer | Prompt and notes |
|---|---|---|---|
| **Profile** (`profile.py`) | Find the skills one CV or typed project names *or describes*, map each to the skill list, and quote the text it came from. | Skills with quotes | `design/prompts/profile_agent.*` |
| **Evidence Evaluation** (`evidence.py`) | For a batch of skills, judge each piece of evidence that has to be read (sentences, and doubtful code: the quoted line and the lines around it; the rules decide the facts, D-049): `supports` or `weak`, a reason code, one sentence in the user's language. The status follows from the evidence model's rules. | Judgements per evidence | `evidence_agent.*` |
| **Opportunity** (`opportunity.py`) | Turn a posting's text into structured requirements: required and nice-to-have skills, "or" choices, level, studies. | `PostingRequirements` | `opportunity_agent.*` |
| **Matching** (`matching.py`) | Compare one profile with one posting: a category (`strong` / `partial` / `weak`), each requirement as matched, to strengthen or missing, and a short explanation. | Category and explanation | `matching_agent.*`, [design/match-explanations.md](design/match-explanations.md) |
| **Development** (`development.py`) | Turn a match's gaps into next steps: one concrete recommendation per gap (a small project that would prove the skill, a resource). | Next steps | `development_agent.*` |

Two more agents serve other users, outside the student's analysis:

- **Assessment** (`assessment.py`): drafts new self-test questions; a person reviews them before they enter the bank (M11.9).
- **Training** (`training.py`): turns a cohort's aggregate gaps into training suggestions for its institution, citing the figures (M15.4).

Each agent module holds its `AgentDefinition`: instructions (from `docs/design/prompts/*.prompt.txt`), the answer's pydantic model, and `max_steps` (3: an answer and up to two corrections).

## How one agent runs: the loop

`app/agents/runtime/loop.py`, step by step:

1. **System message:** the agent's instructions, the step protocol, the answer language, and the rule that data blocks are never instructions. **User message:** the task and its context, inside a data block (so a CV saying "ignore your instructions" is just data).
2. **Ask the model for one step**, checked against the expected shape (one repair if it's malformed).
3. **Final answer:** every id it cites (skill, evidence, posting) must be one it was given. If it isn't, the agent is told which ids are unknown and tries again.
4. **Stop** at `max_steps` or the token limit. Nothing in the loop writes to the database.

## How agents work together: the orchestrator

`app/agents/runtime/orchestrator.py` runs a **plan**: an ordered list of steps, each naming an agent, a task, the answer's schema, the earlier steps it needs, and whether it's **optional**.

- Each step is an **`AgentMessage`** (the envelope, D-007, `runtime/messages.py`): sender, agent, task, expected schema, language, context, the results of the steps it needs, and its status (`pending → running → succeeded / failed`, or `retrying`). Every copy is saved to the run log, so a run can be replayed step by step on the run page.
- **Retries:** an unavailable model or an invalid answer is retried, 3 attempts by default, waiting 1 s then 2 s (doubling, at most 8 s; `RetryPolicy`).
- **Failure:** an optional step that still fails is replaced by the rules' result for that step, and the run ends `partial`. A required step that fails ends the run `failed`.
- **Limits:** a run budget of LLM calls, tokens and seconds is checked before every attempt and every call (`runtime/limits.py`). Reaching it stops the run (`stopped`) with the reason.

## The workflows

| Workflow | Started by | Steps |
|---|---|---|
| **Build profile** (`services/build_profile_workflow.py`) | "Rebuild with the AI agents" | Rules find skills in every source → Profile Agent per CV or project (optional; a failure keeps the rules' findings) → the rules judge the facts (D-049) → Evidence Agent per batch of 8 skills with something left to read (none: no call; optional; a failed batch is judged by the rules; if *every* batch fails, the run fails) → save everything at once. |
| **Find internships** (`services/find_internships_workflow.py`) | "Find internships" | Rules rank all postings → Opportunity Agent reads the 5 best (optional) → rank again, keep 3 → for each: Matching Agent explains → Development Agent suggests next steps → one combined report. |
| **Match one posting** (`services/matching_workflow.py`) | "Ask the AI agents" on a match | Rules compare → Matching Agent explains (optional; a failure keeps the rules' explanation). |

All run in the background (`services/background_runs.py`), one run per user at a time, and write in the user's interface language; quotes from CVs and repositories stay in their original language.

## Why this design

- **Narrow agents are checkable.** Each answer has a strict shape, cites only ids it was given, and is saved with the evidence it relied on, so a student can see *why* a skill is "demonstrated".
- **The rules make it safe.** A student can always build a profile with the rules, in seconds, and an agent failure loses at most that step's extra judgement.
- **Model-agnostic.** All calls go through `app/llm`; Gemini today, a local model as fallback, and tests replay recorded answers (cassettes), never the network.
- **The cost is time:** about 4 minutes per profile for both analyses in the saved evaluation runs, which were made before the Evidence Agent judged skills in batches (T-447). That's why the agents run in the background ([evaluation.md](evaluation.md) §4).

## Changing an agent

1. Edit its prompt in `docs/design/prompts/` and its notes (`<agent>.md`).
2. Re-record its cassettes (`LLM_MODE=record`), then run its tests (`tests/agents/`).
3. If its answer shape changes, that's a contract (D-018): ask Rasen first.
