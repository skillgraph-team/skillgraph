# Technical choices: Not tied to one slice

Format and how to add an entry: [README.md](README.md). Find an entry: `grep -rn 'T-033' docs/techlog`.

### D-041 · Removing the single-agent system (no slice)

#### T-352 · How System B was removed: code deleted, data deleted by a migration, tests moved to System C
- **What:**
  - **Deleted:** `agents/single.py`, `services/single_agent_workflow.py`, `docs/design/prompts/single_agent.prompt.txt`, the workflow `find_internships_single`, the evaluation system `single` (`SingleRanking`, the "C minus B" overhead row), three test files, and the five interface labels.
  - **Migration `2026_12_06-d914fefc746d`:** deletes the matches, runs, posting requirements and skills marked `single_agent`, then removes the value from the four CHECK lists.
  - **Tests that used System B as their example now use System C:** quota stop and resume, failure recovery, permissions. The quota test counts 4 jobs instead of 2, because System C also builds the profile.
- **Why:** D-041. Each removed test checked a System B feature. The tests of shared behaviour (quota, recovery, permissions) keep their meaning with the system that remains.
- **Where:** see D-041; `backend/eval/run.py`, `ranking.py`, `summary.py`, `tables.py`, `recovery.py`.
- **Watch out:** the past results in `backend/eval/results/` still contain System B runs; `eval.summary` ignores them now.

### Issue #138 · Fallback when an Evidence Agent batch fails (follow-up to M6.6)

#### T-268 · A failed Evidence Agent batch falls back to the rules' judgement; the run is `partial`
- **What:** Plan 2's batches are now optional steps. A batch that still fails after its retries gets `judge` (System A's judgement, no explanation) for each of its skills' evidence, and the profile is saved. The run ends `partial` (saved as `succeeded` with `optional_steps_failed`, as before), and the run's result has a new list, `judged_by_rules`, shown on the run screen. If **every** batch fails, nothing was judged by the agent, so the run fails as before (first batch as the failed step) and the saved profile is untouched. A run that hits a limit is still `stopped` and saves nothing.
- **Why:** in the M6 checkpoint, 4 of 17 profiles were lost to one failed batch each (`eval/results/checkpoint-m6.md`). The other batches' agent judgements were good and were thrown away.
- **Where:** `run_profile_agents`, `_rules_judgements`, `_as_failed` in `backend/app/services/build_profile_workflow.py`; `ProfileChanges.judged_by_rules` in `backend/app/services/agent_profile.py`; `frontend/src/pages/RunPage.tsx`, `frontend/src/api/runs.ts`, locales `runs.changes.judged_by_rules`.
- **Watch out:** those skills keep `produced_by = "multi_agent"` (the run built the profile); only their links show it, through the rules' reason codes and no explanation. Marking them `rules` would change the skills screen's "Built by…" line, which reads the first skill's value. Not re-measured yet: re-run `eval.run --system agents` to see how many profiles it brings back.

### Repo setup script (no slice)

#### T-078 · `github_setup.py` creates only missing labels
- **What:** `ensure_labels` first lists the repo's labels (`gh label list --json name --limit 200`) and creates only the ones not there yet, like milestones and issues already do. Existing labels keep their current color and description.
- **Why:** `gh label create --force` on an existing label started returning HTTP 500 from GitHub, which stopped the whole setup before it reached the new M11–M16 milestones and issues. Skipping existing labels avoids that call entirely.
- **Also:** `--dry-run` now runs the read calls for real (they change nothing) and skips only the writes. Before, it skipped the reads too, so every dry run listed all labels, milestones and issues as "would create" and couldn't show what was actually new.
- **Where:** `scripts/github_setup.py` (`ensure_labels`, `GH.run`).
- **Watch out:** changing a label's color or description in the script no longer updates GitHub. Edit it on the website (Issues → Labels) instead.

### Session tooling (no slice)

#### T-042 · A hook tells Claude Code sessions about teammates' new work
- **What:** every time a prompt is sent, a `UserPromptSubmit` hook runs `scripts/session_check.py`. At most once every 30 minutes it fetches from GitHub and compares with the previous check. It looks for new commits on `origin/main` by someone other than you, new or updated open PRs, and new branches without a PR. If anything changed, a short note appears in the session; otherwise nothing happens. Its memory is `.git/claude-session-check.json`, one per clone and never committed. The first run only records a starting point.
- **Why:** CLAUDE.md's "Every session, before any work" check only runs when a session starts. A session left open overnight would otherwise never notice teammates' pushes.
- **Where:** `.claude/settings.json` (`hooks`), `scripts/session_check.py`.
- **Watch out:** it never blocks a prompt. If you're offline or `gh` is missing, it stays silent and tries again on the next prompt. Run `python scripts/session_check.py --force` to check by hand. To turn it off, remove the hook in `/hooks` or in `.claude/settings.json`. Commits are matched to you by git `user.name`.

### Token budget chore (no slice, 2026-12-11)

#### T-361 · Technical choices live in `docs/techlog/M<n>.md`, decisions stay in DECISIONS.md
- **What/why:** the 275 KB log left DECISIONS.md (now ~55 KB), one file per milestone plus `other.md`; numbers and text unchanged (360 before and after). Every tool call resends context, so smaller files cost fewer tokens.
- **Where:** `docs/techlog/`; find an entry with `grep -rn 'T-033' docs/techlog`.

#### T-362 · Slices live in `docs/milestones/M<n>.md`; MILESTONES.md is an index
- **What/why:** same split for the plan; `scripts/github_setup.py` now reads `docs/milestones/M*.md` in milestone order (`milestone_files`). Its `parse` output is byte-identical to before (18 milestones, 143 slices, 527 items).
- **Where:** `docs/milestones/`, `scripts/github_setup.py`.

#### T-363 · CLAUDE.md keeps the always-needed rules; occasional steps are project skills
- **What/why:** "Finishing", "Reviewing a PR", "A decision" and the Commands moved word for word to `.claude/skills/{finish-slice,review-pr,decide,commands}/SKILL.md`, loaded only when needed. New "Token budget" rules changed two finishing lines (techlog path and 3-line entries; no Handoff for Rasen).
- **Where:** `CLAUDE.md` (15.2 → 8.7 KB), `.claude/skills/`.

#### T-364 · `scripts/locale_keys.py` edits a text in en, fr and ar at once
- **What/why:** `set` / `get` / `delete` / `check` by dotted key without opening the 97 KB of locale JSON; French spacing applied automatically. Key parity is also tested by `frontend/src/locales/locales.test.ts`.
- **Where:** `scripts/locale_keys.py`.

### Audit fixes (#146, 2026-12)

#### T-442 · The safe fetcher connects to the IP it checked (closes T-425's gap)
- **What/why:** each request goes to the checked IP (`copy_with(host=ip)`), with the name as the `Host` header and as `sni_hostname`, so TLS still checks the certificate against the name; clients for user-given addresses use `trust_env=False` (a proxy would connect for us). Status and type are checked before the body is read; the portfolio crawl tries at most 8 links in 60 s.
- **Where:** `backend/app/ingestion/safe_fetch.py`, `portfolio_pages.py`. Tests route fake sites by `request.headers["host"]`, not `request.url.host` (now the IP).

#### T-443 · Files are deleted after the commit, written before it with clean-up on failure
- **What/why:** `delete_account` / `delete_source` delete rows and return the step that deletes the files; the API runs it after `commit()`, so a failed commit loses nothing. Uploads unlink their file if the flush or commit fails (`cv_uploads.discard_file`).
- **Where:** `backend/app/services/{accounts,sources,cv_uploads,certificate_uploads}.py`, `backend/app/api/{account,sources,certificates}.py`.

#### T-444 · `send_digests` commits after each email; the build workflow never builds a plan over MAX_PLAN_STEPS
- **What/why:** the one service that commits, so a failed send never re-sends earlier digests. Text sources and Evidence Agent batches past 20 keep the rules' result (like a failed optional step) instead of a refused plan.
- **Where:** `backend/app/services/notifications.py`, `build_profile_workflow.py`.

#### T-445 · Self-tests and confirmations update only their skill in an agent-built profile
- **What/why:** they used to rebuild the whole profile with the rules, wiping the agents' judgements and explanations. Their evidence is rules-only anyway (D-040), so `add_rules_only_source` saves it, links it to its skill with the rules' judgement and recomputes only that skill; a rules-built profile is still rebuilt. Rasen chose this on 2026-12-21.
- **Where:** `backend/app/services/skill_profile.py`, called from `self_test_evidence.record_self_test` and `confirmations.confirm`.

### Fewer Gemini calls (2026-12-22)

#### T-446 · Matching no longer has the Evidence Agent judge weak skills again (replaces T-269's step 2)
- **What/why:** the re-check sent the same evidence to the same prompt that built the profile; in the saved matching eval it ran 7 times and changed nothing. Removing it saves up to 5 calls per matched posting on Gemini's free tier. `rechecked` is gone from the API; older saved reports still load.
- **Where:** `backend/app/services/matching_workflow.py`, `find_internships_workflow.py`, `matches.py`, `report.py`.

#### T-447 · The Evidence Agent judges a batch of skills in one call (replaces T-221's one call per skill)
- **What/why:** the instructions are ~5,900 characters and were re-sent for every skill. Batches of at most 8 skills / about 24 pieces (the answer must fit `llm_max_output_tokens`) cut the test profiles from 244 calls to about 38 on Gemini's free tier. A skill the agent doesn't judge gets the rules' judgement; if every batch fails the run still fails, so a better earlier profile is never replaced. Measured live (17 profiles, 2026-12-22, all answers from Gemini): 72 LLM calls against 306–340 in the three saved runs, status accuracy 90 % (87–89 %), confidence 90 % (87–88 %), precision 90 % (91 %), recall 99 % (96–98 %). The saved runs were partly answered by the local model, so the quality figures aren't a pure before/after.
- **Where:** `backend/app/agents/evidence.py`, `batches_of` in `build_profile_workflow.py`, `docs/design/prompts/evidence_agent.prompt.txt`.

#### T-448 · The weekly re-sync starts no agent run when the sources are the same as at the agents' last build
- **What/why:** each build saves a hash of the sources it read (`sources_fingerprint` in the run's result); the job compares it with the sources now. Compared with the last build, not the last import, so a user over the weekly cap isn't forgotten. No schema change; a build from before this has no hash and is rebuilt once.
- **Where:** `backend/app/services/source_fingerprint.py`, `resync.py`, `backend/app/jobs/resync.py`.

#### T-449 · Matching with the rules keeps an agent's match that still holds (changes M7.6's "latest result wins")
- **What/why:** the Match button erased the agents' explanations and next steps. They're kept while the posting asks for the same skills and the profile has the same status and confidence for each; the evidence links are refreshed, since a rebuild gives evidence new ids. Otherwise the rules' match replaces it as before.
- **Where:** `_keep_agent_match` in `backend/app/services/matches.py`.

#### T-450 · An agent's match is kept only in the user's current language (narrows T-449)
- **What/why:** after a language switch the Match button kept an explanation in the old language. The rules' match replaces it, since its codes are shown in any language; the agents can be asked again.
- **Where:** `match_all_with_rules` in `backend/app/services/matches.py`.

#### T-451 · Postings and their requirements are loaded in two queries, and matches saved in one
- **What/why:** matching with the rules ran 148 statements for 35 postings and "Find internships" 77 (one or more per posting); now 13 and 2. `eager_defaults` is off for `matches`: its timestamps are set by the database, and reading them back made SQLAlchemy insert the rows one by one. The daily alerts now skip a new posting without requirements instead of stopping at it.
- **Where:** `postings_for_matching` in `matches.py`, `requirements_by_posting` in `opportunities.py`, `Match` in `backend/app/db/models/opportunities.py`.

#### T-452 · One path builds a profile, whoever judges it (changes M4.5's and M6.4's separate code)
- **What/why:** the rules' build and the agents' build each had an 8-way "which kind of source is this?" ladder and their own save code. Now both read findings from `source_findings` and save with `save_profile` (no run id = built by the rules), so a new kind of source is added in one place, and a kind without a finder is an error instead of being skipped silently. The eight `save_*_evidence` wrappers are gone.
- **Where:** `backend/app/services/source_findings.py`, `profile_save.py` (was `agent_profile.py`), `skill_profile.py`, `build_profile_workflow.py`.

#### T-453 · The agent tool system is gone (replaces T-182, T-184, T-188, T-189 and the read tools of M5.2)
- **What/why:** no agent used a tool: each gets everything in its context, which costs one call instead of a conversation. An agent that can't call anything is also safer against orders hidden in a CV. The text sent to the agents is unchanged, except that the "you cited unknown ids" reply no longer mentions tool results. Bring tools back from git (before this commit) if an agent ever has to look things up.
- **Where:** `backend/app/agents/runtime/loop.py`, `steps.py`, `definition.py`; `permissions.py`, `read_tools.py` and `read_only.py` removed.

#### T-454 · The run log keeps a task's context once, and the run page doesn't read message contents (changes T-202)
- **What/why:** the context (a whole CV, or a batch of evidence) was saved with every copy of a message, and the run page loaded all of it every 2 seconds only to read an error code. On the local runs a saved "build profile" goes from 52 to 20 kB and "find internships" from 45 to 24 kB. Nothing is lost: the other copies' context is the first one's. Older runs keep their full copies.
- **Where:** `_add_messages` and `get_run` in `backend/app/services/run_log.py`.

#### T-455 · The Profile Agent stays: it finds what the rules miss on messy CVs
- **What/why:** on 8 made-up messy CVs (typos, no headings, skills described without their name) the rules alone find 63% of the skills; with the agent it's 93-96% over 3 runs, for one call per CV and 1-2 wrong skills per run. On the 17 tidy CVs it adds little: 7 right skills and 14 wrong by the labels, several of them debatable (pytest tests → unit testing). Real CVs are expected to be nearer the messy ones.
- **Where:** `backend/eval/profile_agent.py`, `eval/data/messy_cvs/`, `eval/results/profile-agent-*.md`.
- **Watch out:** the same author wrote the messy CVs and their expected skills (before the first run), so read the numbers as a direction. Set `GEMINI_MODEL=gemini-3.5-flash-lite`: `gemini-3.8-flash` allows only 20 free requests a day (Google's 429 answer, 2026-12-22), and the limits are per model.
