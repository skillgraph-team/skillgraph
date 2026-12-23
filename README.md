# SkillGraph

**SkillGraph checks your CV against your code**: which skills your code backs up, which nothing backs up, and which ones your CV forgot. Then it matches you with internship postings and says what to work on next. In English, French and Arabic. Built by a team of four as a semester startup project.

## What it does

A student uploads a CV and links GitHub. SkillGraph lists their skills, and links each one to its **evidence** with a status: *claimed* (only listed), *demonstrated* (supported by work: code that uses it, or a CV sentence describing what was done), *assessed* (confirmed by a person from a verified organization) or *unverified* (evidence too weak).

From GitHub it reads up to 12 code files in each public repository, finds the skills used in them, and checks whether the student has commits in each file. The Skills page compares the CV with that code. It then matches the profile with internship postings and explains each match and its gaps, with next steps. **The 33 postings that come with SkillGraph are made up.** A match that nothing but the CV supports says so.

**Version 1 is for computer science and AI students and graduates**, whose work is mostly code. The idea is wider: check a CV against the person's own work. Other fields, such as mathematics and biology, are planned (D-032, M17).

**What it can't tell:** code shows that a project uses a skill, not that the student understands it. More limits: [docs/evaluation.md](docs/evaluation.md), section 7.

Students choose what verified employers may see; institutions see figures about groups of students, never a person.

Under the hood, **fixed rules** build a first profile in seconds, and a **multi-agent system** (five specialised agents, a custom orchestrator, no framework) does the deeper analysis in the background, falling back to the rules when an agent fails.

New here? Read in this order:
1. [docs/USER_GUIDE.md](docs/USER_GUIDE.md): what a user sees, screen by screen
2. [docs/architecture.md](docs/architecture.md): how it's built
3. [docs/agents.md](docs/agents.md): the agents and how they work together
4. [docs/evaluation.md](docs/evaluation.md): how well it works, and its limitations

## Project documents


- **Original project report:** [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md)
- **Spec (what we're actually building):** [docs/SPEC.md](docs/SPEC.md)
- **Plan (milestones and slices):** [docs/MILESTONES.md](docs/MILESTONES.md)
- **Decisions:** [docs/DECISIONS.md](docs/DECISIONS.md)
- **Rules for coding agents (and humans):** [CLAUDE.md](CLAUDE.md)
- **Glossary:** [docs/GLOSSARY.md](docs/GLOSSARY.md)
- **Board:** see the "SkillGraph" Project linked to this repo

## How we work

The project is split into milestones (M0 to M18) and small **slices** ([docs/MILESTONES.md](docs/MILESTONES.md)). Each slice is a GitHub issue on the board that says what to build, why, what to read first, the steps, and how to know it's done. Anyone can take any slice, with whatever tool they use.

1. **Pick** an unassigned slice on the board whose `Depends on` slices are all Done.
2. **Claim** it: assign yourself and set Status to *In Progress*.
3. **Do it**, one slice per session or chat:
   - Claude Code: just say "let's do M3.5"; CLAUDE.md tells it the steps
   - Claude chatbot: [docs/CHAT_KIT.md](docs/CHAT_KIT.md)
   - Google Antigravity: [docs/CHAT_KIT_ANTIGRAVITY.md](docs/CHAT_KIT_ANTIGRAVITY.md)
   - Any other coding agent: it reads `AGENTS.md`
4. **Open a pull request** that closes the issue, with the template filled in, including a plain-language review guide.
5. **Review:** Rasen reviews and merges teammates' pull requests ("review PR 12" in Claude Code). Rasen's own work goes straight to `main`, with a summary on the issue (D-016). Merging or closing moves the card to Done.

Rules:
- A claim with no commit for 3 days can be taken over after a message in the group chat.
- Slices marked `contract` (evidence model, schema, message format, API) are approved by Rasen, and later changes need the contract owner's (D-018).
- Rasen's PR review is the only approval your work needs (D-018). The summaries Rasen posts on issues for direct pushes explain how things work, if you want the details.
- A slice was unclear? Improve its text in `docs/MILESTONES.md` so the next person doesn't hit the same question.
- Never commit `.env`, API keys or real people's personal data.
- Unfamiliar term: [docs/GLOSSARY.md](docs/GLOSSARY.md).

## Getting started

Everyone runs the app locally. Install Git, Docker Desktop (or Docker Engine), [uv](https://docs.astral.sh/uv/), Node.js LTS, and either GitHub Desktop + VS Code (chatbot workflow, `docs/CHAT_KIT.md` part B) or the GitHub CLI `gh` (Claude Code workflow). The commands below can also be run from GitHub Desktop's *Repository → Open in Terminal*.

```bash
gh auth login
git clone https://github.com/skillgraph-team/skillgraph.git
cd skillgraph
cp .env.example .env
docker compose up -d db          # from M0.3
cd backend && uv sync && uv run alembic upgrade head && uv run pytest   # from M0.2/M0.3
cd ../frontend && npm install && npm run dev                            # from M0.4
```

Then load the data, in `backend/` (once, and again after the data files change):

```bash
uv run python -m app.skills.taxonomy           # the skill list
uv run python -m app.opportunities.seed        # the 33 made-up internship postings
uv run python -m app.opportunities.extract --system rules   # their requirements
uv run python -m app.assessments.bank          # the self-test questions
uv run python -m app.assessments.practical     # the practical tasks
uv run uvicorn app.main:app --reload           # the API, http://localhost:8000/docs
```

GitHub imports work without a token (GitHub allows 60 requests an hour, enough for one import of 10 repositories); set `GITHUB_TOKEN` in `.env` for more.

Reading certificate **images** needs [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) with English and French (`winget install UB-Mannheim.TesseractOCR` on Windows, then put `fra.traineddata` from [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) in its `tessdata` folder, or in a folder named by `TESSDATA_PREFIX`; `apt install tesseract-ocr tesseract-ocr-fra` on Linux). Without it, everything else works and PDF certificates still do.

The app works without any AI: the rules build profiles and matches. For the agents, set `LLM_MODE=live` and a provider in `.env` (`GEMINI_API_KEY`, or a local [Ollama](https://ollama.com) with `OLLAMA_MODEL`); see `.env.example`. Tests never call a model: they replay recorded answers.

If you use Claude Code (it updates the board for you), also run `gh auth refresh -s project` once.

_This section is completed and checked by every member in slice M0.6._
