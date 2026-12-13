# Database schema v1

**Contract** (M2.4, D-019). **Owner: Rasen.** Change it only through a new migration, and for anything that changes meaning, with the owner's approval.
Code: `backend/app/db/models/` (one file per area), allowed values in `backend/app/db/values.py`, migration `backend/migrations/versions/2026_11_23-a3c8991e349d_schema_v1.py`.
Evidence definitions behind these tables: `docs/design/evidence-model.md`.

## The diagram

Arrows point from a row to the row it belongs to. **Bold** tables hold a user's personal data and are deleted with the user.

```mermaid
erDiagram
    users ||--o| profiles : "has one"
    profiles ||--o{ education : ""
    profiles ||--o{ experience : ""
    profiles ||--o{ manual_projects : ""
    users ||--o{ sources : "uploaded / connected"
    manual_projects ||--o| sources : "is read as"
    sources ||--o{ evidence : "quoted in"
    users ||--o{ evidence : ""
    users ||--o{ user_skills : ""
    skills ||--o{ user_skills : ""
    user_skills ||--o{ user_skill_evidence : "backed by"
    evidence ||--o{ user_skill_evidence : "cited by"
    skills ||--o{ skill_aliases : "other names"
    skills ||--o{ skill_relations : "child / parent"
    opportunities ||--o{ opportunity_requirements : "asks for"
    skills ||--o{ opportunity_requirements : ""
    users ||--o{ matches : ""
    opportunities ||--o{ matches : ""
    users ||--o{ agent_runs : "optional"
    agent_runs ||--o{ agent_messages : "in order"
    agent_runs ||--o{ user_skills : "computed by (optional)"
    agent_runs ||--o{ matches : "computed by (optional)"
    skills ||--o{ assessments : "tested by"
    assessments ||--o{ assessment_questions : ""
    users ||--o{ assessment_attempts : "takes"
    assessments ||--o{ assessment_attempts : ""
    assessment_attempts ||--o{ assessment_answers : "drew"
    assessment_questions ||--o{ assessment_answers : ""
```

## The tables in plain words

| Area | Table | One row is… | Notes |
|---|---|---|---|
| People | **users** | a login | `email` stored lowercase and unique; `preferred_language` en/fr/ar, default en |
| | **profiles** | the user's profile (one per user) | `github_username`, `github_consent_at` (empty = no consent, import refuses, M3.9); `sharing_level` hidden / skills / skills_with_evidence (default hidden), `sharing_consent_at` (M14.2, D-025) |
| | **education**, **experience** | one entry the user typed (M3.3) | `position` orders the list |
| | **manual_projects** | a project the user described | read as a `sources` row of kind `manual_project` |
| Evidence | **sources** | one thing we read: CV, repo, certificate, manual project, portfolio website, LinkedIn export (D-043) | `language` = detected language; `details` (JSON) = e.g. repo owner, fork flag, language shares; for a certificate its title, issuer, issue date, credential link or id and `link_status` none / unchecked / checked / mismatch with `link_checked_at` (M12.2, M12.3); for a portfolio its URL and pages read (M12.4); `storage_path` = uploaded file to delete with the account, relative to `UPLOAD_DIR`; `text` = plain text read from an uploaded CV (M3.5) or a repo's README (M3.6) |
| | **evidence** | one exact quote that mentions or shows a skill | `type`, `quote` (≤ 300 chars, never translated), `location` (JSON), `language`. No source only for `user_added` |
| | **user_skills** | one skill on one person's profile | `status`, `confidence`, `hidden`, `disputed`, `produced_by` (rules / multi_agent; single_agent was removed, D-041) |
| | **user_skill_evidence** | an evidence link | `judgement` (supports / weak), `reason_code`, `inferred_from` (skill ids), `explanation` (the Evidence Agent's sentence, M6.4; empty for rules) |
| Skill list | skills | one skill | `id` is the readable slug from skills.csv (`postgresql`); `name_en`, `name_fr`, `name_ar`; shared, not personal |
| | skill_aliases | another name for a skill | stored lowercase; one skill per alias |
| | skill_relations | "child belongs under parent" | postgresql → sql → databases |
| Postings | opportunities | one posting, curated or submitted by an employer (M13.3) | `kind` internship / job; `language`; source `url`; `status` pending / approved / rejected / withdrawn; `organization_id` (CASCADE), `submitted_by` (SET NULL), `rejection_reason` (code), `closes_on` |
| | opportunity_requirements | one thing a posting asks for (M7.2) | `kind` skill / experience / qualification, `raw_text` (posting's words), `skill_id` (skills), `min_years` (experience), `importance` required / nice_to_have, `produced_by` rules / multi_agent (each system keeps its own set) |
| | **matches** | latest match of one user with one posting | `score` 0–1, `category`, `details`, `gaps`, `recommendations` (JSON), `language` of the explanations |
| Run log | **agent_runs** | one workflow run by one system | user optional (evaluation runs have none); counters for LLM calls and tokens; `stop_reason`; `result` (JSON) = what it produced, e.g. build_profile's changes (M6.4) |
| | **agent_messages** | one message in a run | `sequence` orders them; full `envelope` as JSON until D-007 is decided |
| Organizations (M13.2) | organizations | an employer, university or training center | `kind`; `verified_at` empty until a platform admin verifies it (D-023, `docs/design/roles.md`); `plan` free / premium (M16.1, D-027; `users.plan` too) |
| | **memberships** | one account in one organization | `role` admin / member; one per (user, organization) |
| | audit_log | one sensitive action | `action`, `actor_id`, `organization_id`, `target_user_id` (SET NULL on delete: entries stay), `details` (codes only) |
| Profile history (M12.7, D-046) | profile_changes | one skill that changed in one rebuild | `build_id`, `skill_id`, `change` (added / removed / changed), `cause` (rebuild / new_source / resync / assessment / correction), status and confidence before and after, `evidence` (a copy: type, source, judgement, reason code); deleted with the user |
| Activation codes (M16.3, D-028) | activation_codes, activation_redemptions | a code that grants premium; one use of it | `code`, `audience` (student / organization), `days`, `max_uses`, `valid_until`; a use is by a user or an organization, once each; `users.plan_expires_at` / `organizations.plan_expires_at` say when premium ends |
| Usage (M16.8) | usage_counts | one product event's count on one day | `day`, `event` (signed_up / source_added / profile_built / match_opened / assessment_finished), `count`; no user id or anything that could name a person |
| Institutions (M15.2) | cohorts | one invite code of a university or training center, per programme and year | `code` (8 characters, unique), `closed_at` (no new links); CASCADE from the organization |
| | institution_links | one student linked to one cohort | `consented_at`; unique per student and cohort; CASCADE from the user and the cohort (D-026, `docs/design/institutions.md`) |
| Assessments (M11.4) | assessments | one quiz (later: practical task) for one skill | `format` quiz / practical_task; at most one of each per skill; shared |
| | assessment_questions | one multiple-choice question | `difficulty` easy / medium / hard; `prompt_*`, `options_*`, `explanation_*` in **both** en and fr (all required); `correct_option` = the answer key, never sent to the browser; `status` approved / pending / rejected (only approved ones are drawn), `origin` bank / agent, `reviewed_by` (M11.9) |
| | **assessment_attempts** | one try by one user | `content_language` en / fr; `started_at`, `deadline_at` from the server clock; once finished: `finished_at`, `score` / `max_score`, `passed`, `incomplete` (time ran out); `details` (practical tasks, M11.6: the submitted repo and its last check) |
| | **assessment_answers** | one drawn question of an attempt | `position` = screen order; `chosen_option` and `correct` filled when graded |

## Rules the database enforces

- **Allowed values** for every fixed list (language, source kind, evidence type, judgement, status, confidence, system, run status, posting kind, importance). They're text columns with a CHECK. The lists live in `app/db/values.py`.
- **Deleting a user deletes everything personal** (ON DELETE CASCADE from `users` down every bold table). Skills, postings and requirements stay. Test: `tests/db/test_delete_user.py`.
- **A skill can only cite its own user's evidence.** `user_skill_evidence.user_id` is part of both foreign keys, to `user_skills (id, user_id)` and to `evidence (id, user_id)`.
- `unverified` is always `low` confidence. One `user_skills` row per (user, skill). One `matches` row per (user, posting).
- An evidence quote is at most 300 characters. Evidence has a source unless it is `user_added`.
- A `sources` row has `manual_project_id` exactly when its kind is `manual_project`. Deleting the project deletes its source and evidence.
- Skill ids are lowercase slugs; aliases are lowercase; a skill can't be its own parent; `score` is between 0 and 1.
- An attempt is finished exactly when it has a result (`finished_at` set ⇔ `passed` set); an incomplete attempt is never passed. A user has at most one open attempt per assessment (partial unique index). Both language versions of a question have the same number of options, and `correct_option` points to one of them.
- A user has at most one `running` agent run (partial unique index, M5.7 / D-035); evaluation runs have no user and aren't limited.
- Deleting a skill that a profile or posting uses is refused (RESTRICT). Deleting a run keeps the skills and matches it computed (their `agent_run_id` becomes empty).

## Rules left to the code (services and the M4.4 / M6.3 validator)

- Every `user_skills` row has at least one link ("no skill without a source").
- Status and confidence are exactly what the evidence-model rules compute from the links.
- `supports` is never used on `cv_education`, `repo_dependency` or `repo_readme`, nor on a `repo_language` link that fails the 10 % / owned / not-a-fork test.
- `assessed` is written only for a skill with a supporting `assessment` link (D-020, `docs/design/assessments.md`); turning attempts into evidence is M11.8.
- Quiz rules (6 questions, 9 minutes, 5 to pass, 24 h wait, 3 attempts in 30 days): `app/assessments/rules.py`, applied by `app/services/assessments.py`.
- A manual project's source belongs to the same user as the project.

These need data from several rows, which plain CHECK constraints can't see. Triggers could do it, but they'd hide logic where few people look.

## Where the "decide later" items live

| Need | Where | Slice |
|---|---|---|
| Education, experience, manual projects | own tables | M3.3 |
| GitHub consent | `profiles.github_consent_at` | M3.9 |
| Portfolio consent | `profiles.portfolio_consent_at` | M12.4 |
| Weekly re-sync switch | `profiles.resync_enabled` (on by default) | M12.6 |
| A certificate's typed entry | `sources.education_id` / `sources.linked_experience_id` (SET NULL; only on certificates, at most one) | M12.2 |
| Sharing with employers | `profiles.sharing_level`, `profiles.sharing_consent_at` | M14.2 |
| Gaps and recommendations | JSON on `matches` | M8.1–M8.3 |
| User's preferred language | `users.preferred_language` | M3.3 |
| Source / quote / posting language | `sources.language`, `evidence.language`, `opportunities.language` | M3.5, M4.x |
| Certificate, portfolio and LinkedIn details | `sources.details` (JSON), kinds `certificate`, `portfolio`, `linkedin_pdf`; type `portfolio_project` | M12.1 (D-043), M12.2–M12.5 |
| Skill names in three languages | `skills.name_en`, `name_fr`, `name_ar` | M4.1, M4.9 |
| Message envelope columns | `agent_messages.envelope` (JSON) for now | M2.5 / D-007 |
| Match categories | `matches.category`, no fixed list yet | M7 |

## Changing the schema

1. Change the model in `backend/app/db/models/`.
2. `cd backend && uv run alembic revision --autogenerate -m "<what changed>"`, then read the generated file.
3. **Autogenerate doesn't notice changed CHECK lists.** If you changed `app/db/values.py`, add `op.drop_constraint(...)` and `op.create_check_constraint(...)` by hand.
4. `uv run pytest`: `test_models_match_the_migrations` fails if the models and migrations disagree.
5. Never edit a merged migration; add a new one.
