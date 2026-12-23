# Architecture

_M10.5. How SkillGraph is built, for someone opening the repository for the first time. The agents have their own page: [agents.md](agents.md). Terms: [GLOSSARY.md](GLOSSARY.md)._

## The big picture

```mermaid
flowchart LR
    UI["frontend/<br>React + Vite<br>en / fr / ar"] -->|HTTP, cookie login| API["backend/app/api<br>FastAPI"]
    API --> SVC["app/services<br>business logic, ALL saving"]
    SVC --> RULES["app/skills<br>fixed rules"]
    SVC --> RT["app/agents/runtime<br>orchestrator, loop"]
    RT --> AG["app/agents/*.py<br>one module per agent"]
    AG --> LLM["app/llm<br>Gemini, Ollama,<br>record / replay"]
    SVC --> ING["app/ingestion<br>CV text, GitHub"]
    SVC --> DB[("PostgreSQL<br>app/db, Alembic")]
```

One rule holds it together: **only `app/services` writes to the database, and agents never write or call outside services.** An agent gets plain JSON and returns a checked pydantic answer; the service decides what to save. This keeps every agent testable without a database or network.

## The layers

| Folder | What it does | Start reading at |
|---|---|---|
| `frontend/src` | React screens, one page per route. All text from `locales/{en,fr,ar}.json`; Arabic is right-to-left (CSS logical properties only). Styles from `styles/tokens.css` and `styles/components.css` (D-039). | `App.tsx`, `pages/` |
| `backend/app/api` | FastAPI routes: login, input checks, who may see what, and turning domain errors into HTTP errors. Returns codes and data, never sentences (the frontend translates). | `app/main.py` |
| `backend/app/services` | One module per job: build a profile, match, report, sharing, contact requests… The only layer that saves anything. | `build_profile_workflow.py` |
| `backend/app/skills` | The **rules**: the skill list (taxonomy) with names and aliases in English and French, finders that spot skills in a CV, repos (their code included) and postings, the status rules, the comparison of the CV with the code, and rule-based matching and gaps. | `taxonomy.py`, `status_rules.py`, `code_finder.py`, `code_check.py` |
| `backend/app/ingestion` | Turns a CV (PDF or Word) into text and reads public GitHub repositories: languages, README, dependency files, and up to 12 code files each, with whether the person has commits in them (D-048). | `cv_text.py`, `github_repos.py`, `code_files.py` |
| `backend/app/agents` | The multi-agent system: the runtime (`runtime/`) and the agents. See [agents.md](agents.md). | `runtime/orchestrator.py` |
| `backend/app/llm` | The only door to a language model: providers (Gemini, Ollama) in a fallback list, answer checking with one repair, and cassettes (recorded answers) for tests. | `client.py` |
| `backend/app/db` | SQLAlchemy models and Alembic migrations, PostgreSQL. | [design/schema.md](design/schema.md) |
| `backend/app/assessments` | Self-test question bank and practical tasks (M11). | `data/README.md` |
| `backend/eval` | The evaluation: test profiles, labels, scoring. Results in [evaluation.md](evaluation.md). | `run.py` |

## What happens when a student uses it

1. **Upload a CV / link GitHub.** `app/ingestion` reads the text and repositories. On **Build my profile**, the **rules** find skills and save a first profile, in seconds. Every skill points to its evidence (a quote, a repository file, a project), with a status: *claimed*, *demonstrated*, *assessed* or *unverified* ([design/evidence-model.md](design/evidence-model.md)). No skill without a source. The Skills page compares the CV with the code (evidence model section 11).
2. **Rebuild with the AI agents** (`POST /runs {"workflow": "build_profile"}`) starts a **background run** (`services/background_runs.py`, one at a time per user). The Profile Agent finds skills the rules missed; the fixed rules judge the evidence that is a fact, and the Evidence Agent the sentences and the doubtful code (D-049). When it ends well, the agents' profile replaces the rules' one; if it fails, nothing is saved and the rules' profile stays.
3. **Find internships** (`workflow: find_internships`): the rules rank all postings, the agents read the best ones, match, and suggest next steps for the gaps. **Ask the AI agents** on one match (`POST /matches/{id}/agent-run`) does the same for a single posting.
4. **Every run is logged** step by step (`agent_messages`), and the run page shows it: which agent did what, retries, tokens, and why it ended.
5. **Report, sharing and employers:** the student can print a report, choose what verified employers may see ([design/sharing.md](design/sharing.md)), and accept or decline contact requests. Institutions see only figures about groups of at least 10 students ([design/institutions.md](design/institutions.md)).

## Language model access

- **Model-agnostic (D-005).** The answer shape is stated in the prompt as a JSON Schema, which works on any provider. Today: Gemini (hosted) first, a local Ollama model as fallback (`LLM_PROVIDERS`).
- **`LLM_MODE`**: `replay` (tests: answers come from cassettes, never the network), `record` (call the model and save the answers), `live`.
- **Every answer is checked** against its pydantic model; one repair request if it's wrong, then an error the orchestrator can retry.

## Limits and safety

- Every agent run has explicit limits: steps per agent (`max_steps`), and per run a budget of LLM calls, tokens and seconds (`runtime/limits.py`; for example 150 calls, 600,000 tokens, 15 minutes to build a profile).
- Agents' context goes in **data blocks** that the instructions say are never instructions (`runtime/data_blocks.py`), and an answer citing an id it wasn't given is sent back (`runtime/refs.py`).
- Agent text an employer reads goes through guardrails (`agents/comparison_guardrails.py`): no hiring verdicts, no personal traits, no quotes from a CV, no skill called shown when only the candidate describes it; if one is found, the employer sees the rules' explanation instead.
- Secrets only in `.env` (never committed); see `.env.example` for every setting.

## Where to go next

- [agents.md](agents.md): the agents, the orchestrator and the message envelope.
- [evaluation.md](evaluation.md): how well it works, and its limits.
- [DECISIONS.md](DECISIONS.md): why things are the way they are (search for the D-number).
- `docs/techlog/`: smaller technical choices, by milestone.
- [USER_GUIDE.md](USER_GUIDE.md): every screen, as a user sees it.
