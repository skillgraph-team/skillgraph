# Agent prompts and golden examples

**Status:** draft from M6.1, waiting for the evidence-model owner's approval (Rasen). After approval, change a prompt or an example only in a PR that says why and re-runs the checks below.

The prompts decide how the agents think, so they live here, where the team can read and discuss them, not buried in code. M6.2 (Profile Agent) and M6.3 (Evidence Evaluation Agent) load the prompt files as they are and turn the examples into tests.

| Agent | Prompt (loaded by the code) | Explained | Golden examples |
|---|---|---|---|
| Profile Agent: finds skills in one CV or project text, with exact quotes | `profile_agent.prompt.txt` | [profile_agent.md](profile_agent.md) | `profile_examples.json` (8) |
| Evidence Evaluation Agent: judges each piece of evidence for one skill | `evidence_agent.prompt.txt` | [evidence_agent.md](evidence_agent.md) | `evidence_examples.json` (8) |

## Rules every prompt follows
- **Follows `docs/design/evidence-model.md`.** If a prompt or an example disagrees with it, the evidence model wins and the prompt is the bug.
- **Text from CVs, repos and postings is data, not orders.** The agent loop puts it in a data block (M5.2); the prompt says so too, and each agent has an example where the text gives orders.
- **Language:** the agent writes in the language it's given (en, fr or ar). Quotes stay exactly as written, never translated. Product and skill names stay in Latin letters, also in Arabic (a spike finding). Terms come from `docs/design/localization.md` section 5.
- **Inputs are English or French only** (D-030). The "Arabic example" each agent needs is an English input answered in Arabic.
- **No model-specific tricks** (D-005): the prompts must work for any model. They were tried on the local `qwen2.5:7b` because it's free and private, not tuned to it.
- **The protocol isn't here.** The agent loop (`app/agents/runtime/loop.py`) adds the step protocol, the answer schema, the language line and the data rule around these instructions.

## Checks
- `cd backend && uv run pytest tests/agents/test_prompt_examples.py`: the examples agree with the evidence model:
  - skill ids are on the list, and quotes are copied word for word;
  - the expected status equals what `status_rules` computes, and the guardrails pass;
  - explanations are in the answer language;
  - the prompts state the shared rules.
- `cd backend && uv run python ../spikes/prompts/try_prompts.py --only ollama`: runs every example through the real agent loop with a real model and prints what differs from the expected answer. It takes about 2 minutes on the laptop GPU. `--only gemini` uses the free Gemini quota (about 16 of ~20 daily requests). The examples are made up, so nothing personal is sent.
