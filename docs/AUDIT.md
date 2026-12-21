# SkillGraph Codebase Audit (2026-12-21)

Read-only audit of the `skillgraph` repository covering backend API/auth/security/privacy, backend agents/LLM/services/ingestion/jobs/assessments, frontend UI/state/i18n/a11y/security, Docker/config, and the live local PostgreSQL database (`skillgraph-db-1`).

No code, database rows, or git state were changed during this audit.

---

## Baseline Checks & Environment Snapshot

- **Backend static checks:** `ruff check .` (pass), `ruff format --check .` (pass, 445 files), `mypy --strict app` (pass, 216 files).
- **Frontend checks:** `eslint .` (pass), `tsc --noEmit` (pass), `vitest run` (pass, 38 files / 341 tests), `scripts/locale_keys.py check` (pass, en/fr/ar match).
  - Test noise observed: `AuthProvider.tsx:59` triggers `saveLanguage('/api/profile')` on language switches even when unauthenticated/in fake-backend tests, logging `BackendUnreachableError` to stderr.
- **Database (`skillgraph-db-1`, `postgres:16`):** Healthy. `skillgraph` (12 MB, 34 tables, migration head `579e6c686cec`) and `skillgraph_test` (11 MB).
  - Live `skillgraph` counts: `245` skills, `37` opportunities, `180` assessment questions, `28` users (`28` unverified), `16` sources, `25` expired `email_tokens`.
  - Live `agent_runs` history:
    - 1 `build_profile` (`multi_agent`) hit `stop_reason=max_time` on `judge_1` after **15m43s** (`llm_calls=10`, `tokens_in=22106`, `tokens_out=4276`).
    - 1 `build_profile` (`multi_agent`) failed with `step_crashed` on `judge_1`.
    - 1 `find_internships` (`multi_agent`) marked `status=succeeded` in 0.34s even though **all 7 LLM steps failed** (`optional_steps_failed`).
- **Leaked test artifacts in `backend/storage/`:** **19,747 files (58.18 MB)**
  - `outbox/`: **17,583** `verify_email.json` files (6.72 MB, e.g., `new.student@example.com`, `cookie@example.com`).
  - `uploads/`: **2,158** files (51.46 MB) across **2,266** UUID subdirectories (~108 empty directories).
  - `llm_cassettes/`: 6 files. `github_cache/`: 0 files.
  - Backend `pytest` was skipped during the audit to avoid creating more leaked files.
- **Areas verified as clean:**
  - Password hashing uses Argon2id (`pwdlib`) with `verify_dummy()` for unknown-email timing equalization.
  - Cookies are `HttpOnly`, `SameSite=Lax`, configurable `Secure`.
  - Ownership isolation consistently scopes student resources to `user.id` and org endpoints return `404` to non-members.
  - Path traversal guards: server-generated UUID filenames + allowlisted extensions, `file.is_relative_to(root)` in `app/web.py`, SHA-256 cache keys in `github_client.py`.
  - One-time email tokens use `secrets.token_urlsafe(32)` and store SHA-256 hashes only.
  - Agent runtime properly escapes `<`, `>`, `&` in `<data>` blocks, enforces read-only tool allowlists, re-validates answer refs, and uses `SET TRANSACTION READ ONLY` in Postgres.
  - `activation_codes.py` uses `.with_for_update()`; `usage.py` uses atomic `INSERT ... ON CONFLICT DO UPDATE` without PII.
  - Frontend has 0 physical CSS properties (`margin-left`, `padding-right`, etc.), 0 `dangerouslySetInnerHTML`/`eval`/`innerHTML`, and 0 broken internal `<Link>`/`navigate()` routes.
  - `datetime.now(UTC)` is used consistently across audited backend modules.

---

## 1. High-Priority Bugs & Security Issues

### Security, Auth & Privacy

- [ ] **Candidate de-anonymization via GitHub `repo` in `attempts` endpoint**
  - **Where:** `backend/app/services/confirmations.py:157-194`, `backend/app/services/practical_tasks.py:72-79`, `backend/app/api/confirmations.py:64-79`
  - **Issue:** Employer candidate cards are pseudonymous (`candidates.py:25-28`), and GitHub usernames require an accepted contact request with `share_github=true`. However, `confirmations.attempts()` returns `repo=attempt.details.get("repo")` (`owner/name`), immediately revealing the student's real GitHub username to any verified employer seeing a candidate code when `attempts-sharing` is enabled.
  - **Additional issues in `confirmations.py`:** `attempts()` omits the `VIEWS_PER_DAY` rate limit. `confirm()` (lines 197-249) lets any verified employer/university insert a `confirmation` `Source` into a student's profile using only a candidate code — with no relationship/consent check, no rate limit, and no lock/constraint preventing concurrent duplicates.
  - **Fix:** Redact/omit the repo owner unless the org has an accepted contact request with `share_github=true` (or switch to per-org consent); add rate limiting and audit logging; enforce a uniqueness constraint/row lock on `(student_id, org_id, skill_id)` confirmations.

- [ ] **Cross-org IDOR & unhandled 500 via unvalidated `opportunity_id` in contact requests**
  - **Where:** `backend/app/services/contacts.py:85-128`, `backend/app/api/contacts.py:49-65`, `backend/app/services/contacts.py:143-159`, `backend/app/services/notifications.py:165-194`
  - **Issue:** `request_contact()` inserts `opportunity_id` without checking it exists, belongs to `org_id`, or is visible (`is_visible`). A nonexistent UUID triggers a Postgres FK `IntegrityError` (**500**). Another org's posting UUID (including `pending`, `rejected`, or `withdrawn`) succeeds and leaks that posting's `title` in `my_requests` and `list_notifications`.
  - **Fix:** Validate `Opportunity.id == opportunity_id`, `Opportunity.organization_id == org_id`, and `is_visible(row)`; raise `OpportunityNotFoundError` → `404`.

- [ ] **Forced organization membership & email existence oracle**
  - **Where:** `backend/app/services/organizations.py:118-137, 194-195`, `backend/app/api/organizations.py:119-128`, `backend/app/services/posting_moderation.py:86-87`
  - **Issue:** Any authenticated user can create unlimited organizations (`POST /organizations`) and call `POST /organizations/{id}/members` with arbitrary emails. Returns `404 user_not_found` vs `201` (with `user_id` UUID) vs `409 already_member`. Silently adds existing users (including platform admins) without consent, exposing their email in member views and blocking admins from verifying/moderating that org.
  - **Fix:** Replace direct `add_member` with an invite-acceptance workflow returning uniform `202`; cap unverified org creation per user.

- [ ] **SMTP `starttls()` skips TLS certificate & hostname verification**
  - **Where:** `backend/app/email/sender.py:44-49`
  - **Issue:** `smtp.starttls()` is called without `context=`. In Python 3.12 stdlib, `context=None` falls back to `ssl._create_stdlib_context()`, which does **not** verify server certificates or hostnames. SMTP credentials and reset/verification links are vulnerable to MITM in `EMAIL_MODE=smtp`.
  - **Fix:** Pass `context=ssl.create_default_context()`.

- [ ] **No session/JWT revocation on password reset, password change, or logout**
  - **Where:** `backend/app/auth/tokens.py:4-7, 25-45`, `backend/app/services/accounts.py:63-72`, `backend/app/services/account_emails.py:84-90`, `backend/app/api/auth.py:163-165`, `backend/app/api/current_user.py:31-44`
  - **Issue:** Previously issued JWTs remain valid until `exp` (24h default), even after a password reset or logout.
  - **Fix:** Add `token_version` (int) on `users`, embed `tv` in the JWT, verify in `get_current_user` (zero extra DB queries since `User` is already fetched).

- [ ] **DNS rebinding (TOCTOU) SSRF & unthrottled outbound fetches**
  - **Where:** `backend/app/ingestion/safe_fetch.py:16-18, 93-129`, `backend/app/api/portfolio.py:33-36`, `backend/app/api/certificates.py:45-48`, `backend/app/ingestion/portfolio_pages.py:106-124`
  - **Issue:** `SafeFetcher.check()` resolves DNS and verifies `ip.is_global`, then hands the hostname URL to `httpx`, which resolves DNS a second time. `httpx.Client` also omits `trust_env=False` (proxy env vars can bypass checked IPs). `read_portfolio()` can perform up to 24 sequential requests (up to 240s) with no per-user rate limit and only checks `robots.txt` for the pre-redirect host.
  - **Fix:** Pin the resolved IP at connection time (preserving TLS SNI & `Host` header), pass `trust_env=False`, add per-user rate limits and an overall wall-clock budget, and re-check `robots.txt` on cross-host redirects.

- [ ] **Practical task anti-cheat bypass & crash on empty repositories**
  - **Where:** `backend/app/assessments/submission_check.py:55-58, 99-128`
  - **Issue 1 (crash):** `github.get(f"/repos/{repo}/commits/{default_branch}")` returns `None` on empty repos (404/409); line 56 immediately subscripts `commit["sha"]` (`TypeError`). Same risk for `tree` on the next line.
  - **Issue 2 (bypass):** If a student pads a `.py` file past 1 MB, GitHub's contents API returns `encoding: "none"` with no `content`, so `_forbidden()` returns `False` and skips the AST check entirely. `_called()` also only checks `ast.Name` calls (`__import__`, `exec`, `eval`), missing `builtins.__import__`, `getattr(__builtins__, "eval")`, etc.
  - **Fix:** Handle `None` responses gracefully; fail or reject oversized student `.py` files when `encoding != "base64"`; harden forbidden-call detection (or rely on sandboxed execution).

### Backend Logic, Reliability & Data Integrity

- [ ] **`confirm()` and `record_self_test()` wipe entire multi-agent profiles**
  - **Where:** `backend/app/services/confirmations.py:248`, `backend/app/services/self_test_evidence.py:80` (also triggered during lazy expired-attempt close in `services/assessments.py:280, 380, 468, 542`)
  - **Issue:** Both call System A `build_profile(session, user, cause="assessment")`, overwriting all `multi_agent` judgements and explanations across every skill.
  - **Fix:** Update only the affected skill's evidence/status (or preserve agent-produced judgements for unaffected skills).

- [ ] **Checked/mismatched certificates sent to Evidence Agent during matching**
  - **Where:** `backend/app/services/matches.py:107`, `backend/app/services/matching_workflow.py:134-148`, `backend/app/agents/evidence.py:226-239`
  - **Issue:** `profile_for_matching()` filters out `self_test` and `assessment` evidence, but does not exclude certificates with `link_status` `"checked"` or `"mismatch"`. `match_with_agents()` can therefore overwrite factual issuer-verified judgements. Also, direct calls with `self_test` or `assessment` crash `_fix()` with `KeyError`/`IndexError`.
  - **Fix:** Exclude issuer-checked/mismatched certificates using the same `rules_only()` helper as `build_profile_workflow.py:303-308`.

- [ ] **`FallbackProvider._wait_if_all_rest_briefly()` ignores `deadline.remaining()`**
  - **Where:** `backend/app/llm/fallback.py:58, 88-94`
  - **Issue:** When all providers are resting for `<= 60s`, it sleeps the full wait without checking the run deadline (e.g., sleeping 55s with only 2s left).
  - **Fix:** Check `deadline.remaining()` before sleeping and clamp/abort if exceeded.

- [ ] **`httpx.Client` leak in `build_provider()`**
  - **Where:** `backend/app/llm/factory.py:36`
  - **Issue:** Creates a new `httpx.Client()` on every `build_provider()` / `build_client()` call and never closes it across workflows, extractors, and jobs.
  - **Fix:** Reuse a shared client or manage lifecycle with a context manager / `close()`.

- [ ] **`BackgroundRuns.futures` memory leak & post-rollback crash on deleted account**
  - **Where:** `backend/app/services/background_runs.py:100, 129-130`
  - **Issue:** Completed futures are never removed from `self.futures` (unbounded memory growth). In `_execute()`, after `session.rollback()`, `run_log.fail_run(session, run, "run_crashed")` / `finish_run()` mutates the expired `run` ORM object; if the user deleted their account mid-run, this raises `ObjectDeletedError` / `StaleDataError`.
  - **Fix:** Prune finished futures via done-callback or cleanup; reload `run` by ID after rollback and exit cleanly if `None`.

- [ ] **Orphan uploaded files on disk when DB flush/commit fails**
  - **Where:** `backend/app/services/cv_uploads.py:51-52`, `backend/app/services/certificate_uploads.py:101-102`
  - **Issue:** `path.write_bytes(data)` runs before `session.flush()` and commit, with no `try/except` calling `path.unlink(missing_ok=True)`.
  - **Fix:** Wrap DB persistence in `try/except` and delete the file on failure (or write atomically after validation).

- [ ] **`send_digests()` sends emails before committing `emailed_at`**
  - **Where:** `backend/app/services/notifications.py:261-263`, `backend/app/jobs/notifications.py`
  - **Issue:** Emails are sent inside the loop while only calling `session.flush()`; a single commit happens after the loop. If email #50 throws an SMTP error, `emailed_at` rolls back for #1–49 and re-runs send duplicate digests.
  - **Fix:** Commit `emailed_at` per email (or immediately after each successful send).

- [ ] **Weekly resync job runs `start_agent_run()` outside `try/except` after `session.commit()`**
  - **Where:** `backend/app/jobs/resync.py:90-94`
  - **Issue:** `session.commit()` expires ORM attributes on `user`; if the user was deleted concurrently or `start_agent_run` fails, the entire resync job crashes and skips all remaining users.
  - **Fix:** Capture primitive `user_id`/`language` before commit and wrap `start_agent_run` in `try/except`.

- [ ] **Test suite writes real files to `backend/storage/`**
  - **Where:** `backend/tests/conftest.py` (no global override for `upload_dir`, `email_outbox`, `github_cache_dir`)
  - **Issue:** Caused **17,583** leaked files in `outbox/` and **2,158** files (`51.46 MB`) in `uploads/`.
  - **Fix:** Add an `autouse` fixture redirecting all storage dirs to `tmp_path`, then remove the leaked artifacts.

### Frontend

- [ ] **Quiz submission retry permanently blocked after a transient error**
  - **Where:** `frontend/src/components/QuizForm.tsx:45, 54-65`, `frontend/src/pages/SelfTestPage.tsx:82-101`
  - **Issue:** `QuizForm` sets `sent.current = true` before invoking `onSubmit(answers)`. If `submitAttempt()` fails with a transient error (network/500), clicking "Submit my answers" again silently does nothing until the user reloads the page.
  - **Fix:** Reset `sent.current = false` when `onSubmit` rejects (or manage submission state in `SelfTestPage` and pass it as a prop).

---

## 2. Medium-Priority Bugs

### Security, Privacy & API

- [ ] **Small-group privacy leaks in `protection.py`**
  - **Where:** `backend/app/analytics/protection.py:29-50`, `backend/app/services/cohort_analytics.py:111-116, 159-196`
  - **Issue:** `against_parts(whole, parts)` allows `residual == 0`, revealing that a hidden cohort has exact count `0`. In `protect_row()`, when hidden cells exist and one visible cell equals `total`, all hidden cells can be deduced as exact `0`.
  - **Fix:** Suppress `whole` when hidden parts exist and `residual == 0`; suppress `total` (or the remaining visible cell) when `visible_sum == total` and hidden cells exist.

- [ ] **Missing rate limits across auth, email, LLM, GitHub, and fetch endpoints**
  - **Where:** `POST /auth/signup`, `POST /auth/verify-email/send` (no hourly cap unlike `RESETS_PER_HOUR = 3`), `POST /auth/forgot-password` (no IP cap + timing side-channel for unknown emails), `POST /auth/password`, `POST /account/delete`, `POST /auth/reset-password`, `POST /auth/verify-email`, `GET /analytics`, `POST /analytics/training`, `POST /sources/github`, `POST /sources/portfolio`, certificate link checks.
  - **Fix:** Add centralized rate limiting and an hourly verification-email cap; equalize timing or send reset emails asynchronously.

- [ ] **Unhandled `NoRequirementsError` (HTTP 500)**
  - **Where:** `backend/app/api/cohort_analytics.py:42, 46-61, 77-95`, `backend/app/api/candidates.py:72-77, 100-120`
  - **Issue:** Neither router includes `NoRequirementsError` in `HANDLED` (unlike `api/matches.py:77-78`).
  - **Fix:** Catch `NoRequirementsError` and return `409 Conflict` (`{"code": "no_requirements"}`).

- [ ] **Missing `cookie_secure=True` prod guard & security headers**
  - **Where:** `backend/app/config.py:45, 111-114`, `backend/app/auth/cookies.py:17-26`, `backend/app/main.py`, `backend/app/web.py`
  - **Issue:** `Settings` doesn't enforce `cookie_secure=True` when `app_env == "prod"`. Neither app sets `Referrer-Policy: no-referrer` (important since reset/verify/unsubscribe tokens travel in query strings), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`/CSP `frame-ancestors 'none'`, or `HSTS`.
  - **Fix:** Add a `model_validator` for `cookie_secure` in prod and add security-header middleware.

- [ ] **`FailureLimiter` O(N) lock scan, unbounded memory, and global email lockout DoS**
  - **Where:** `backend/app/auth/rate_limit.py:43-67`, `backend/app/api/auth.py:141-156`
  - **Issue:** `fail()` scans every key under a global lock; distinct email sprays grow memory without bound and slow logins for everyone. Global email lockout (5 failures) lets an attacker lock out any victim for 15 minutes from any IP.
  - **Fix:** Cap max keys with periodic pruning/LRU eviction; key email lockout by `(email, ip)` or use progressive backoff.

- [ ] **Concurrency race conditions (missing row locks / unique constraints)**
  - `backend/app/services/account_emails.py:116-125` (`_use`): no `.with_for_update()` — one-time verification/reset token can be used twice concurrently.
  - `backend/app/services/organizations.py:140-172, 206-213` (`_keep_an_admin`): concurrent demotions/removals can leave 0 admins.
  - `backend/app/services/contacts.py:101-127` & `db/models/contacts.py:22-43`: daily/weekly caps and duplicate pending check lack locking / partial unique index on `(organization_id, student_id) WHERE status = 'pending'`.
  - `backend/app/services/assessments.py:303-337` & `services/practical_tasks.py:55-88`: no `.with_for_update()` on `AssessmentAttempt`.
  - `backend/app/services/confirmations.py:224-228`: Python loop duplicate check with no lock/unique constraint.
  - `backend/app/services/plans.py:113-126`: unlocked check-then-write limits (`documents`, `active_postings`, `agent_runs_per_week`, `contact_requests_per_week`).
  - `backend/app/services/candidate_comparison.py:116-117`: checks `VIEWS_PER_DAY` once before recording 2–5 views (can exceed cap by up to 4).

- [ ] **Plan limit bypass when editing a rejected posting**
  - **Where:** `backend/app/services/employer_postings.py:138-152`
  - **Issue:** `edit()` moves a `rejected` posting back to `pending` without calling `plans.check_organization(session, org, "active_postings")`.

- [ ] **Credential link check path-redirect bypass**
  - **Where:** `backend/app/ingestion/credential_pages.py:86, 139-144`
  - **Issue:** After redirects, only `host` is re-checked against `issuer.hosts`, not `issuer.path`. A redirect to a different path on the same host (e.g., forum/profile page containing holder name and title) can pass as `checked`. `fetcher.robots(url)` also follows redirects outside `issuer.hosts`.

- [ ] **Severe N+1 queries & full-table HMAC scans**
  - `backend/app/services/candidates.py:114-133` (`search`) and `:148-154` (`resolve` — scans all shared students computing HMAC on every call).
  - `backend/app/services/cohort_analytics.py:144-153` (`_raw` — per-student `User` + `profile_for_matching` queries repeated per cohort).
  - `backend/app/services/confirmations.py:173-190` (`attempts` — one answers/questions query per attempt).
  - `backend/app/services/institutions.py:86-92, 193-210` (`list_cohorts` — one `COUNT(*)` per cohort).
  - `backend/app/services/contacts.py:130-140, 204-219` (`organization_contacts` — two queries per accepted contact).

### Backend Logic, Agents, LLM & Ingestion

- [ ] **`build_profile()` leaves stale `agent_run_id` when rebuilding with rules**
  - **Where:** `backend/app/services/skill_profile.py:165`
  - **Issue:** Sets `produced_by="rules"` without clearing `row.agent_run_id`, so `list_skills` keeps returning the old run's `agent_language`.

- [ ] **Plan crashes with `ValidationError` on large profiles (>20 text sources or >160 skills)**
  - **Where:** `backend/app/agents/runtime/orchestrator.py:70` (`MAX_PLAN_STEPS = 20`), `backend/app/services/build_profile_workflow.py:196, 244`

- [ ] **Retry backoff sleep ignores `RunBudget` deadline**
  - **Where:** `backend/app/agents/runtime/orchestrator.py:335-343`

- [ ] **Duplicate resource IDs not deduplicated in `check_training`**
  - **Where:** `backend/app/agents/training.py:218-226`

- [ ] **Malformed provider responses or `Retry-After` values raise uncaught exceptions**
  - **Where:** `backend/app/llm/providers/http.py:51, 102, 117` (`float()` accepts `inf`/`nan`/negative), `gemini.py:62`, `ollama.py:95` (non-dict JSON/choices raise `AttributeError`).

- [ ] **Files deleted before DB delete/commit in `delete_account` and `delete_source`**
  - **Where:** `backend/app/services/accounts.py:83-88`, `backend/app/services/sources.py:53-54`
  - **Issue:** If the DB delete/recompute/commit fails afterwards, files are permanently lost while DB rows still reference missing `storage_path`s.

- [ ] **`assert user is not None` in workflow `_run()` crashes if account deleted before worker starts**
  - **Where:** `backend/app/services/matching_workflow.py:255`, `backend/app/services/find_internships_workflow.py:375`

- [ ] **`GitHubClient.get()` wipes ETag on 304 without `ETag` header & doesn't catch JSON decode errors**
  - **Where:** `backend/app/ingestion/github_client.py:93, 101`

- [ ] **`github_repos.py` crashes on null contributor login & silently returns empty content for >1 MB files**
  - **Where:** `backend/app/ingestion/github_repos.py:112, 159`

- [ ] **`SafeFetcher._get()` downloads up to 1 MB before checking HTTP status or `Content-Type`**
  - **Where:** `backend/app/ingestion/safe_fetch.py:127, 143`

- [ ] **`certificate_fields._never_title()` rejects pure non-ASCII (e.g., Arabic-only) certificate titles**
  - **Where:** `backend/app/ingestion/certificate_fields.py:184` (`all([]) == True` on lines without ASCII alphanumerics)

- [ ] **15 missing foreign key indexes in PostgreSQL**
  - `activation_codes.created_by`
  - `audit_log.target_user_id`
  - `contact_requests.opportunity_id`
  - `contact_requests.sender_id`
  - `matches.agent_run_id`
  - `notifications.contact_request_id`
  - `opportunities.submitted_by`
  - `profile_changes.skill_id`
  - `sources.education_id`
  - `sources.linked_experience_id`
  - `user_skill_evidence.(user_id, evidence_id)` and `(user_id, user_skill_id)`
  - `user_skills.agent_run_id`
  - (Plus verify index column order on composite FKs `fk_user_skill_evidence_*`.)

### Frontend

- [ ] **CSV formula injection (CWE-1236)**
  - **Where:** `frontend/src/analytics/exportCsv.ts:19-22`
  - **Issue:** `cell()` doesn't check `\r` or neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r` (e.g., in `posting.title`).

- [ ] **Unchecked `confirmed_at` date can crash `SkillCard` (and entire app — no ErrorBoundary)**
  - **Where:** `frontend/src/components/SkillCard.tsx:107-116`

- [ ] **Unhandled promise rejection & silent failure on log out**
  - **Where:** `frontend/src/components/AccountMenu.tsx:64`, `frontend/src/auth/AuthProvider.tsx:73-77`

- [ ] **Stale AI `training` suggestions shown after switching cohort/postings**
  - **Where:** `frontend/src/components/TrainingSuggestions.tsx:20-26`, `frontend/src/pages/InstitutionDashboardPage.tsx:178`

- [ ] **`ReportPage` polling bugs (sticky error alert, overlapping `never`/`run` UI, race)**
  - **Where:** `frontend/src/pages/ReportPage.tsx:79-91`

- [ ] **`RunPage` polling wipes loaded run on transient error & races on overlapping fetches**
  - **Where:** `frontend/src/pages/RunPage.tsx:56-76`

- [ ] **New-posting form not cleared after creation**
  - **Where:** `frontend/src/components/PostingForm.tsx:34-43`, `frontend/src/pages/OrganizationPostingsPage.tsx:48-58, 104-111`

- [ ] **File input DOM element not cleared after certificate upload**
  - **Where:** `frontend/src/components/CertificateUpload.tsx:79-81`

- [ ] **Stale closure in `SourcesPage` delete handler**
  - **Where:** `frontend/src/pages/SourcesPage.tsx:70`

- [ ] **Stale state on URL/param changes & missing cancellation**
  - `MatchPage.tsx:157-165`, `PracticalTaskPage.tsx:45-49`, `SelfTestPage.tsx:45-59`, `CandidateSearchPage.tsx:46-48, 79`, `HistoryPage.tsx:20-28`, `CandidatePage.tsx:29-36`, `SentRequestsPage.tsx:23-27`, `OrganizationPostingsPage.tsx:39-45`, `TaskCheck.tsx:33` (and `PracticalTaskPage` keeps auto-polling every 15s on permanent 401/403/404 errors).

- [ ] **`AuthProvider.refresh()` ignores `null` (401/logged-out) response**
  - **Where:** `frontend/src/auth/AuthProvider.tsx:79-85`

- [ ] **Missing double-submit protection (~20 mutation handlers)**
  - `SkillsPage.tsx:50-58` (`buildWithAgents`), `MatchPage.tsx:167-175` (`askAgents`), `ContactRequestsPage.tsx:48-58`, `ModerationPage.tsx:31-40, 95-103`, `OrganizationPostingsPage.tsx:60-68`, `OrganizationsPage.tsx:37-47`, `NotificationsPage.tsx:44-61` (also stale closure on rapid toggles), `ForgotPasswordPage.tsx:20-29`, `ResetPasswordPage.tsx:22-35`, `ContactForm.tsx:31-40`, `EntrySection.tsx:59-68`, `SourceList.tsx:26-35`, `PortfolioConnect.tsx:138-156`, `GitHubConnect.tsx:141`, `ResyncSwitch.tsx:22-31`, `AttemptsSharing.tsx:23-30`, `SharingSettings.tsx:45-55`, `PlanCard.tsx:36-47`, `CohortCodes.tsx:24-32`, `SkillCard.tsx:58-72`, `EmailNotice.tsx:18-25`.

- [ ] **Missing `encodeURIComponent` on path params in two API modules**
  - **Where:** `frontend/src/api/plans.ts:34, 38`, `frontend/src/api/privacy.ts:67, 73, 78`

- [ ] **`uploadCv` XHR lacks `onabort`/`ontimeout`/abort handle; non-204 invalid JSON returns `null`**
  - **Where:** `frontend/src/api/sources.ts:78-107, 127`, `frontend/src/api/client.ts:87`

- [ ] **`InstitutionDashboardPage` posting filter hardcoded to page 1**
  - **Where:** `frontend/src/pages/InstitutionDashboardPage.tsx:104`

---

## 3. Low-Priority Bugs & Edge Cases

### Backend

- [ ] `budget.check()` runs before non-LLM steps in `backend/app/agents/runtime/orchestrator.py:335`, potentially failing/stopping a run right after hitting `max_llm_calls`.
- [ ] `find_internships_workflow._run()` (`backend/app/services/find_internships_workflow.py:399`) overwrites posting requirements without checking if the posting changed/closed/deleted mid-run.
- [ ] Changing GitHub username leaves the old username's cache behind (`backend/app/services/github_imports.py:64`).
- [ ] `list_notifications()` hardcodes `.limit(50)` with no pagination (`backend/app/services/notifications.py:176`).
- [ ] `portfolio_pages.read_portfolio()` checks `robots.txt` only against the pre-redirect URL (`backend/app/ingestion/portfolio_pages.py:109-112`).
- [ ] `cv_text._table_lines()` deduplicates cells by text instead of merged-cell identity (`backend/app/ingestion/cv_text.py:168`).
- [ ] `certificate_file.file_type_of()` requires `%PDF-` at byte 0 (`backend/app/ingestion/certificate_file.py:67`), inconsistent with `cv_text.py:93`.
- [ ] `importers/base.py:81, 93, 98` doesn't deduplicate identical postings within the same source.
- [ ] Undelivered `EmailToken` committed when `_try_to_send` swallows SMTP errors (`backend/app/api/auth.py:134-136, 183-190, 205-207, 235-240`), burning reset quota or returning misleading `202 {"status": "sent"}`.
- [ ] Missing input validation/bounds: `confirmations.py:67, 83` & `contacts.py:51` (`code` missing `max_length=20`), `contacts.py:39` (whitespace-only message), `auth.py:66` (whitespace-only password), `auth.py:55` (permissive `_EMAIL` regex), `assessments.py:67-70, 91-94` (duplicate `question_id` silently overwritten), `notifications.py:25-28` (`ReadIn.ids` missing `max_length`), `cohort_analytics.py:66` (non-unique `posting_ids`).
- [ ] Secret reuse: `backend/app/services/candidates.py:107-109` reuses JWT `SECRET_KEY` for HMAC candidate codes (rotating `SECRET_KEY` invalidates all candidate codes).
- [ ] No audit log on `assessment_kit` (`backend/app/services/confirmations.py:131-154`), which serves the full approved quiz bank with answer keys to any verified org member.
- [ ] Missing pagination on `GET /admin/organizations`, `GET /admin/postings`, `GET /admin/audit` (hardcoded `limit=100`), `GET /organizations/{id}/contacts`, `GET /profile/contact-requests`.
- [ ] `email/sender.py:33-36` file-mode timestamp collisions under concurrent sends; `smtp` mode blocks request threads up to 30s.
- [ ] `safe_fetch.py:134-138` uses quadratic `body += chunk` and decompresses gzip/brotli before enforcing `MAX_BYTES`.
- [ ] `github_client.py:149-162`: `forget_cached_user` deletes unreadable JSON files globally and clears shared public cache files if two users imported the same username.
- [ ] Mutating `GET` endpoints commit DB writes (`profile.py`, `github_consent.py`, `portfolio_consent.py`, `resync.py`, `notifications.py` preferences, `assessments.py` list).
- [ ] `api/sources.py:86` and `api/certificates.py:70` read full file bytes before `plans.check_user(..., "documents")`.
- [ ] Misplaced docstring in `backend/app/api/auth.py:103-104`.
- [ ] `date.today()` (local server timezone) used instead of UTC date in `build_profile_workflow.py:376`, `posting_moderation.py:54`, `repo_evidence.py:40`, `usage.py:41, 52`, `visibility.py:26, 38`, `importers/base.py:76`.
- [ ] `submission_check.py:85`: re-running a passing GitHub Actions workflow after deadline flips it to `submitted_late`.
- [ ] `agents/matching.py:139`: `"chance"` substring check flags unrelated words like `"enhanced"` / `"merchandise"`.
- [ ] `ingestion/cv_text.py:99`: zip-bomb check trusts forgeable `item.file_size` header.
- [ ] `ingestion/certificate_file.py:90`: mutates global `pytesseract.pytesseract.tesseract_cmd` per call (thread-safety).

### Frontend (Validation, i18n, A11y, Security Defense-in-Depth)

- [ ] Whitespace-only inputs pass native `required` and submit `""` after `.trim()` (`OrganizationsPage.tsx:94`, `PostingForm.tsx:55, 67`, `PlanCard.tsx:86`, `CohortCodes.tsx:53`).
- [ ] Stale closure in `QuizForm.tsx:91` radio handler (`setAnswers({ ...answers, ... })`).
- [ ] Unguarded `t()` enum lookups in `SkillCard.tsx:189-194` and `ModerationPage.tsx:46`.
- [ ] Unhandled rejection on `void auth.refresh()` in `VerifyEmailPage.tsx:26`.
- [ ] Uncancelled fetches / missing `active` flags in `NotificationBell.tsx`, `SearchPage.tsx`, `SkillGraphPage.tsx`, `SkillsPage.tsx`, `MatchesPage.tsx`, `SourcesPage.tsx`, `InstitutionDashboardPage.tsx`, `ComparePage.tsx`, `ContactRequestsPage.tsx`, `ModerationPage.tsx`, `OrganizationsPage.tsx`, `NotificationsPage.tsx`, `PlanPage.tsx`, `CertificateUpload.tsx`, `PortfolioConnect.tsx`, `ResyncSwitch.tsx`, `PlanCard.tsx`, `SharingSettings.tsx`, `AttemptsSharing.tsx`, `ProfileViewsTable.tsx`.
- [ ] `ComparePage.tsx:37-41` fires API call even when `posting`/`codes` are empty.
- [ ] Unvalidated backend-supplied `<a href>` schemes (missing `http:`/`https:` check) in `ReportBody.tsx:152`, `SourceList.tsx:46`, `TaskCheck.tsx:98`, `TrainingSuggestions.tsx:78`, `MatchPage.tsx:204`, `PracticalTaskPage.tsx:195`, `SearchPage.tsx:117`. (`PortfolioConnect.tsx:21-28` already has an `isWebAddress()` helper that can be reused.)
- [ ] Missing `target="_blank" rel="noreferrer"` on external GitHub link in `SentRequestsPage.tsx:63`.
- [ ] Direct `Intl.DateTimeFormat` bypasses `-u-nu-latn` (Western digits in Arabic, D-012) in `SelfTestPage.tsx:64-68` and `PracticalTaskPage.tsx:52-56`.
- [ ] Hardcoded `"…"` loading text in `UnsubscribePage.tsx:29`.
- [ ] Missing `<h1>` during loading/error states in `InstitutionDashboardPage.tsx:153` and `OrganizationPostingsPage.tsx:79`.
- [ ] Missing loading states in `SentRequestsPage.tsx:37`, `ModerationPage.tsx:110`, `OrganizationPostingsPage.tsx:82`, `OrganizationsPage.tsx:54`, `NotificationsPage.tsx:68`, `InstitutionDashboardPage.tsx:155`, `PlanCard.tsx:54`, `ProfileViewsTable.tsx:35`.
- [ ] `ComparePage.tsx:91`: `dir="auto"` without `lang={language}`.
- [ ] `SearchPage.tsx:93`: `aria-live="polite"` wraps entire results list and pagination instead of just the status count.
- [ ] `SkillStatusChart.tsx:26`: no empty state when all skill totals are withheld (`known.length === 0`).

---

## 4. Config, Operations & Improvement Opportunities

- [ ] **Isolate storage in `tests/conftest.py` and clean up `backend/storage/`** (19,747 leaked files / 58.18 MB).
- [ ] **Align `GEMINI_MODEL` defaults:** `backend/app/config.py:93` and `.env.example:49` still default to `gemini-3.8-flash`, while `render.yaml` and `.github/workflows/resync.yml` switched to `gemini-3.5-flash-lite`.
- [ ] **Tighten `--forwarded-allow-ips "*"` in `docker/start.sh:18`** for direct Docker Compose usage (otherwise clients can spoof `X-Forwarded-For` to bypass the per-IP login limiter).
- [ ] **Separate `CANDIDATE_CODE_SECRET`** (or HKDF subkeys) from JWT `SECRET_KEY`.
- [ ] **Schedule `app/jobs/retention.py`** alongside `resync.yml` so expired `email_tokens` (25 currently in dev DB) and stale rows are pruned regularly.
- [ ] **Add the 15 missing FK indexes** via a new Alembic migration and batch-load N+1 queries.
- [ ] **Atomic cache writes** in `GitHubClient._write_cache()` (temp file + `os.replace`).
- [ ] **Add budget/retry/run-log** to `question_drafts.draft_questions()`.
- [ ] **Async email & job queue** so SMTP, portfolio crawling, and analytics/comparison LLM calls don't block request threads.
- [ ] **Optional `email_verified` gating** for abuse-prone features (creating orgs, importing portfolios/GitHub, uploading files, running LLM workflows).
- [ ] **Invite-based org onboarding & role separation** (restrict `assessment_kit` and candidate contact exports with audit logging).
- [ ] **Frontend resilience & performance:**
  - Add top-level/route React `ErrorBoundary`.
  - Add a proper 404 route instead of redirecting unknown paths to `/` (`App.tsx:305`).
  - Add `AbortSignal` support + centralized 401 redirect in `frontend/src/api/client.ts` (and deduplicate `uploadCertificate` error handling).
  - Code-split heavy routes with `React.lazy` + `Suspense` (especially `/skills/graph` pulling in `@xyflow/react` and `@dagrejs/dagre`).
  - Add a client-side role guard for `/moderation` in `App.tsx`.
  - Extract shared `safeHttpUrl()`, `useAsyncAction` hook, and shared polling/retry logic for `RunPage`, `ReportPage`, and `TaskCheck`.
  - Replace `window.confirm` in `OrganizationPostingsPage.tsx:61` with inline confirmation.
  - Defer `URL.revokeObjectURL(url)` in `exportCsv.ts:51` for broader browser reliability.
  - Paginate `InstitutionDashboardPage` posting filter and `list_notifications`.
- [ ] **Optional GitHub OAuth** for verified repo ownership (currently unverified per D-009).
- [ ] **Privacy tests:** add unit/property tests covering `against_parts` (`residual == 0` with hidden parts) and `protect_row` (`visible_sum == total` with hidden cells).
- [ ] **Keep-awake doc alignment:** `.github/workflows/keep-awake.yml` uses GET (default curl) while recent commits/docs (`288975c`, `docs/deploy.md`) note `HEAD` for cron-job.org; worth keeping the rationale distinct/clear.
