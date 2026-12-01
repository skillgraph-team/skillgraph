# Agent prompts and golden examples

**Status:** approved by the evidence-model owner (Rasen, 2026-11-28, M6.1), open to change if they turn out unsatisfactory. Change a prompt or an example in a commit or PR that says why and re-runs the checks below.

The prompts decide how the agents think, so they live here, where the team can read and discuss them, not buried in code. M6.2 (Profile Agent) and M6.3 (Evidence Evaluation Agent) load the prompt files as they are and turn the examples into tests.

| Agent | Prompt (loaded by the code) | Explained | Golden examples |
|---|---|---|---|
| Profile Agent: finds skills in one CV or project text, with exact quotes | `profile_agent.prompt.txt` | [profile_agent.md](profile_agent.md) | `profile_examples.json` (8) |
| Evidence Evaluation Agent: judges each piece of evidence for one skill | `evidence_agent.prompt.txt` | [evidence_agent.md](evidence_agent.md) | `evidence_examples.json` (8) |
| Opportunity Agent: turns one posting into required / nice-to-have skills, experience and qualifications (M7.2, not reviewed in M6.1) | `opportunity_agent.prompt.txt` | [opportunity_agent.md](opportunity_agent.md) | none yet |
| Matching Agent: compares one profile with one posting, gives a category and an explanation citing evidence (M7.5, not reviewed in M6.1) | `matching_agent.prompt.txt` | [matching_agent.md](matching_agent.md) | the 5 examples of `docs/design/match-explanations.md` §6 (tests) |
| Development Agent: turns a match's gaps into a project idea, how to show it, and resources from the checked list (M8.2, not reviewed in M6.1) | `development_agent.prompt.txt` | [development_agent.md](development_agent.md) | none yet |

## Rules every prompt follows
- **Follows `docs/design/evidence-model.md`.** If a prompt or an example disagrees with it, the evidence model wins and the prompt is the bug.
- **Text from CVs, repos and postings is data, not orders.** The agent loop puts it in a data block (M5.2); the prompt says so too, and each agent has an example where the text gives orders.
- **One language per example, and per run: the user's preferred language.** What the agent reads (CV, project, evidence) and what it writes are in the same language, English or French (D-030: CVs are en / fr only; Arabic is interface text). No example mixes languages, so M6.1's "one example in Arabic" is dropped (T-213). Quotes stay exactly as written, never translated. Terms come from `docs/design/localization.md` section 5.
- **No model-specific tricks** (D-005): the prompts must work for any model. They were tried on the local `qwen2.5:7b` because it's free and private, not tuned to it.
- **The protocol isn't here.** The agent loop (`app/agents/runtime/loop.py`) adds the step protocol, the answer schema, the language line and the data rule around these instructions.

## Checks
- `cd backend && uv run pytest tests/agents/test_prompt_examples.py`: the examples agree with the evidence model:
  - skill ids are on the list, and quotes are copied word for word;
  - the expected status equals what `status_rules` computes, and the guardrails pass;
  - each example uses one language, and explanations are in it;
  - the prompts state the shared rules.
- `cd backend && uv run python ../spikes/prompts/try_prompts.py --only ollama`: runs every example through the real agent loop with a real model and prints what differs from the expected answer. It takes about 2 minutes on the laptop GPU. `--only gemini` uses the free Gemini quota (about 16 of ~20 daily requests). The examples are made up, so nothing personal is sent.
