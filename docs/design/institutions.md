# Institution data rules

**Contract** (D-026, M15.1). **Owner: Rasen.** Every institution feature (M15.2–M15.6) is checked against this page. Roles and verification: `docs/design/roles.md` (D-023); sharing with employers, and our reading of Law 18-07: `docs/design/sharing.md` (D-025). The two consents are separate: sharing with employers says nothing about an institution, and the reverse.

## 1. The rule in one line
A university or training center sees **figures about groups of at least 10 of its linked students**, never a person, unless a student separately agrees to share their own profile with it.

## 2. Linking a student to an institution
**Built (M15.2):** `POST/GET /organizations/{id}/cohorts`, `…/cohorts/{id}/close`; `GET/POST/DELETE /profile/institutions`. Every figure reads `linked_students(org, cohort)` in `backend/app/services/institutions.py`, fresh on every request. The separate profile-sharing consent of §5 isn't built yet.

1. A **verified** institution (a `university` or `training_center` organization) creates a **link code** per programme and year (e.g. "Licence 3 informatique, 2026–27"). Codes can be closed.
2. The student enters the code, sees the consent text (§8): which institution, what it will see, and how to unlink. They link only by accepting it.
3. A student can belong to several institutions (one link per code), and **unlink at any time**: from then on they're out of every figure at once (figures are computed when asked, never stored).
4. Deleting the account removes every link (as today: CASCADE).

## 3. What an institution sees: aggregates only
**Also built (M15.4):** `POST /organizations/{id}/analytics/training`: the Training Agent turns the protected gaps (never a profile) into up to 5 suggestions, each citing the figures, with resources from SkillGraph's list only.

Figures over its **linked** students, for the whole institution or one programme and year. Only these, no free filters:
- How many students have each skill, by status (claimed / demonstrated / assessed).
- The skills most often missing or to strengthen in their matches (M8.1 gaps), by match category.
- How many students have built a profile, imported GitHub, taken self-tests.

## 4. Minimum group size: 10
**Built (M15.3):** `GET /organizations/{id}/analytics` (`backend/app/services/cohort_analytics.py`), with the rules below in `backend/app/analytics/protection.py`, plus one more: for the whole institution, a count is hidden when subtracting the cohorts' visible counts would leave 1–9 students (or a student in two cohorts). Changes over time: D-042 (Open).

- **No figure about fewer than 10 students** is shown, at any level: the group itself (a programme with 8 linked students shows nothing), and every cell of a table (a skill held by 3 students shows "fewer than 10", not "3").
- **No working it out by subtraction:** if one cell of a row or column is hidden, a second one is hidden too (the smallest other), so the total minus the rest never reveals it. Totals are shown only when every hidden cell stays hidden.
- Groups are fixed (institution, programme and year): no combining filters to narrow down to a few people.
- Counts of 10 or more are shown as they are; nothing is rounded.

## 5. Individual data: only with a separate consent
- By default an institution sees **no individual student**: no name, no list of who linked, no profile.
- A student may also choose "share my profile with [institution]" (separate from linking, off by default, revocable at once). Then that institution's staff see the student's profile at the `skills_with_evidence` level of sharing.md §2, with their name. It's logged like employers' views (sharing.md §4).
- Never shared with institutions: the CV file and text, contact details, match results with employers, contact requests, self-test answers.

## 6. What's logged, and for how long
Opening a figure (`cohort_viewed`) and a shared profile (`profile_viewed`) go in the audit log with the member and the institution. Kept 12 months, like employers' views.

## 7. Algeria's personal data law
As in sharing.md §7: explicit consent before linking, information about what's shared, unlinking and deletion at any time. Aggregates of 10 or more aren't personal data in principle, but the linking itself is, so it needs consent. The professional-advice points of sharing.md §7 apply here too.

## 8. Wording
In `frontend/src/locales/{en,fr,ar}.json` under `institution.*` (all three languages). English:

| Key | Text |
|---|---|
| `institution.link_title` | Link to your university or training center |
| `institution.link_intro` | Enter the code your institution gave you. It will see figures about groups of at least 10 students, never you alone. |
| `institution.link_consent` | I agree to link my profile to {{institution}}. It will see only figures about groups of at least 10 students. I can unlink at any time, and it takes effect at once. |
| `institution.unlink` | Unlink |
| `institution.share_profile` | Also share my profile with {{institution}} (my name, skills and what they rest on). I can stop at any time. |
| `institution.too_few` | Fewer than 10 students |
