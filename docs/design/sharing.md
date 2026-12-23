# Sharing profiles with recruiters

**Contract** (D-025, M14.1; extended by D-051). **Owner: Rasen.** Every recruiter-side feature (M14.2–M14.8) is checked against this page. Roles and verification: `docs/design/roles.md` (D-023).

## 1. The rule in one line
Nothing about a student reaches an organization unless the student turned sharing on, at a level they chose, and the organization is a **verified employer**. Turning it off works at once.

## 2. Visibility levels
Stored per student (M14.2: `profiles.sharing_level`, `GET`/`PUT /profile/sharing`). **Off by default**; only the student changes it.

**The gate (code):** every recruiter feature reads `shared_students(minimum)` and `sharing_level_of(user_id)` in `backend/app/services/sharing.py`, fresh on every request, and never anything else.

| Level | Recruiters (members of a verified employer) see |
|---|---|
| `hidden` (default) | Nothing. The student never appears in search, comparison or any count. |
| `skills` | A **pseudonymous candidate card**: skills with their status (claimed / demonstrated / assessed / unverified) and confidence, and whether only the student describes the skill (on the CV or typed in the app; D-051); field of study and degree level. No city: profiles don't store one. |
| `skills_with_evidence` | The card above, plus for each skill a short **evidence summary**: the kind of evidence (CV, GitHub repository, project, experience, self-test, assessment), its date, and the reason code that set the status. |

- **An older consent (D-051, M18.11):** a consent covers the text the student saw. `SHARING_TEXT_DATE` (`backend/app/services/sharing.py`) is when the present text went live. A student who agreed before it keeps sharing at the same level what the old text said; whether only they describe a skill isn't sent (`self_described` is null, and the recruiter sees the status). The Privacy page tells them that the text changed (`text_changed`) and lets them agree again; nothing changes until they do. `agreed_to_present_text` is the only place that decides it, and `shown_skills` (`candidates.py`) the only way a skill reaches search, card and comparison. When the text changes again in what it allows, move the date.
- **Built (M14.3):** `GET /organizations/{id}/candidates` and `/candidates/{code}` (`backend/app/services/candidates.py`). Cards show studies (degree and field) and skills; no city (the sharing text promised one until M10.8, now fixed). Evidence summaries are kind, month and reason code.
- **Built (M14.4):** `POST /organizations/{id}/candidates/compare` compares 2–5 codes against one posting; the Matching Agent sees summaries, never quotes, and its text passes guardrails (no verdict, no personal trait, no quote, and no skill called shown when only the candidate describes it) or the rules' codes are shown.
- **Built (M14.6):** recruiter screens under `/organizations/{id}/`: `candidates` (search; skills picked from `GET /skills/catalog`), `candidates/{code}` (card and contact form), `compare`, `contacts` (sent requests).
- **Pseudonymous** means: no name, photo, email, phone, institution, GitHub username or links. Each organization sees a stable candidate code of its own (`C-4F2A`), different for every organization, so two organizations can't join what they saw.
- **Evidence summaries never quote** the CV or repositories, and never link to them: quotes and repository names can identify a person.
- **Hidden and disputed skills** (the student said a skill is wrong) are never shown, at any level.

## 3. Never shared, at any level
- The CV file and the CV's text.
- Contact details (email, phone), name, GitHub username and links, **until the student accepts that organization's contact request** (§5).
- Match results, gaps, recommendations, agent run logs and messages, practice self-test answers.
- Assessment attempts (questions and answers): shared only for an M11.12 confirmation, with their own consent (D-040).
- Anything about age, gender, origin or other personal traits (SkillGraph doesn't collect them).

## 4. Views are logged and shown to the student
- Every time a candidate appears in an organization's search results, and every time a card is opened or compared, an audit entry is written (`profile_viewed` / `profile_listed`): organization, member, candidate, time. Codes only (D-023).
- The student sees **which organizations viewed their profile, and when** (M14.7), not which member.
- **Built (M14.7):** `GET /profile/sharing/views`: per organization, times listed and times opened or compared, and the last time, for the last 12 months (`profile_views` in `backend/app/services/sharing.py`). Screens: `/privacy` (setting and views) and `/contact-requests` (inbox).
- View entries are **kept 12 months**, then deleted by the daily job `python -m app.jobs.retention` (`delete_old_views` in `services/sharing.py`). Other audit entries follow `roles.md`.
- Rate limits per organization (M14.3) stop bulk copying of candidates.

## 5. Contact requests
1. A member of a verified employer sends a request to a candidate code, with a short message (and optionally a posting).
2. The student accepts or declines. **Declining reveals nothing**: the organization sees only "no answer", the same as a request that expired. Unanswered requests **expire after 30 days**.
3. **Accepting shares, with that organization only:** name and email. GitHub links only if the student ticks them in the answer.
4. The student can withdraw an accepted contact; SkillGraph then stops showing the details to that organization. The consent text says plainly that SkillGraph can't recall what a recruiter already copied.
- **Built (M14.5):** organization side `POST /organizations/{id}/candidates/{code}/contact` (message up to 1000 characters, optional posting) and `GET /organizations/{id}/contacts`; student side `GET /profile/contact-requests` and `POST …/{id}/accept|decline|withdraw` (`backend/app/services/contacts.py`). One pending request per organization and student, 50 a day per organization, audited `contact_requested`; the student gets an in-app notification. The organization sees only `pending`, `accepted` (with the contact details) or `no_answer`: declined, expired, withdrawn and cancelled look the same. Turning sharing off (§6) cancels pending requests and withdraws accepted contacts. Screens: M14.6 (organization), M14.7 (student).

## 6. Turning sharing off, lowering it, deleting the account
| Student does | At once | Organizations keep |
|---|---|---|
| Lowers `skills_with_evidence` → `skills` | Evidence summaries disappear from every recruiter view | Nothing more than at the new level |
| Turns sharing off (`hidden`) | Gone from search, comparison and counts; pending contact requests cancelled; accepted contacts' details hidden from organizations; candidate codes stop resolving | Audit entries only (they name a candidate id, no profile data) |
| Deletes the account | Everything above, and every personal row (as today: CASCADE) | Audit entries with the student's id blanked (SET NULL): anonymous |

- **No copies:** organizations never store a copy of a profile in SkillGraph. Shortlists and comparisons store candidate codes and re-read the profile, through the visibility check, every time. That is how "off" is instant.
- Turning sharing back on starts fresh: the same candidate code per organization, no old requests revived.

## 7. Algeria's personal data law (Law 18-07, amended by Law 25-11 of 24 July 2025)
**This is our reading of public summaries, not legal advice.** The sources disagree on some details of the 2025 amendment, and we haven't read the Official Journal text.

**What we do, and why:**
| Requirement (as we understand it) | What SkillGraph does |
|---|---|
| Prior, explicit, specific consent for processing and for sharing with third parties | Sharing is off by default; the student turns it on with the consent text (§8), and each level is described. Contact details need a second consent per organization (§5). |
| Inform the person: who processes, why, who receives, how long, their rights | The consent text and the privacy page say what's shared, with whom, for how long (§4), and how to stop. |
| Rights of access, correction, objection, deletion | Students see and edit their profile, hide or dispute skills, turn sharing off at any time, and delete their account (all already exist or come in M14.2/M14.7). |
| Keep data no longer than needed | View logs deleted after 12 months; contact requests expire after 30 days; account deletion removes everything. |
| Security and confidentiality; access restricted to what's needed | Verified organizations only; one permission check (`app/auth/permissions.py`); pseudonymous cards; audit log of every view. |
| Logging of access (added by Law 25-11) | The audit log (§4). |

**Where professional advice is needed before a real launch:**
- **Declaration or authorization from the ANPDP** (the national authority) before processing, and what the file must contain.
- **Hosting outside Algeria:** sources say transfers of personal data abroad need the ANPDP's prior authorization. The current deployment (`docs/deploy.md`) is abroad.
- **Data protection officer and impact assessment:** Law 25-11 added both; whether and how they apply to a small platform.
- **Breach notification:** the deadline and to whom (sources say the ANPDP within 5 days, and possibly the people affected).
- The exact consent wording, and whether a student under 18 (unlikely, but possible) needs a guardian's consent.

## 8. Consent text and settings wording
In all three languages in `frontend/src/locales/{en,fr,ar}.json` under `sharing.*`, the single source for M14.7. English:

| Key | Text |
|---|---|
| `sharing.title` | Sharing with employers |
| `sharing.intro` | Verified employers can find you by your skills, only if you turn this on. They never see your CV, your name or your contact details unless you accept their request. |
| `sharing.level.hidden` | Off: no employer can see you |
| `sharing.level.skills` | Skills only: your skills, their status and confidence, whether only you describe a skill (on your CV, your website or here), and your studies (field and degree level), without your name |
| `sharing.level.skills_with_evidence` | Skills and evidence: as above, including whether only you describe a skill, plus what each skill rests on (for example "GitHub repository, 2026"), never quoted |
| `sharing.consent` | I agree that verified employers on SkillGraph may see the information above, at the level I chose, to consider me for internships and jobs. I can change this or turn it off at any time, and it takes effect at once. |
| `sharing.text_changed` (only for an older consent) | This text has changed since you agreed to it. New: employers also see when only you describe a skill, on your CV, your website or here. For now you keep sharing what you agreed to, without this detail. To share it too, tick the box and save. |
| `sharing.views_kept` | Employers' views of your profile are listed for you and kept for 12 months. |
| `sharing.contact_consent` | Share my name and email with this employer. They may keep what they've already seen, even if I withdraw later. |
| `sharing.off_effect` | Turning this off hides you at once and cancels pending contact requests. |
