# Postings and relevance labels

Two files, read by `eval/opportunities.py` (M1.7):

- **`postings.json`**: 33 internship and junior job postings in software engineering (D-032): 19 in English, 14 in French. They are the postings the matching is tested on, **and the seed the app loads** into the `opportunities` table (M7.1): `Posting.row()` gives exactly the column values (a test checks every posting fits the table).
- **`relevance.json`**: 57 pairs of a test profile (`../profiles/`) and a posting, each labeled `relevant: true` or `false`, with a one-line reason. 31 are relevant, 26 are not. They are the answer key for **matching precision** in the evaluation.

## The postings

| Field | What it is |
|---|---|
| `id` | `o01`, `o02`, … Used by the relevance labels. Not stored in the database (it makes its own id). |
| `source` | `made_up` (all of them today) or `collected` (copied by hand from a real posting, see below). Not stored in the database. |
| `title`, `organization`, `kind` (`internship` / `job`), `location`, `language` (`en` / `fr`), `url`, `posted_on`, `description` | The `opportunities` columns. `description` is the posting's full text, with its "required" and "nice to have" parts as plain text: turning it into structured requirements is M7.2's job. |

**All 33 postings are made up** (T-236). They were written by Claude Code to look like typical postings for the roles the test profiles aim at. `organization` is a description ("Logistics software vendor", "Agence web"), never a real company's name, and `url` is empty. The set is built so each profile has both good and bad fits: postings close to a profile's skills, postings with the same role but a missing requirement (Vue.js vs React, Unity vs Unreal, Laravel vs Symfony), postings at the wrong level (a second-year summer internship, a job asking for a year of experience) and postings in another area entirely. There are no postings in Arabic (D-030).

### Adding a real posting
Copy it by hand from a source whose terms allow it (no scraping, SPEC non-goals), set `source` to `collected`, fill in `url` and `posted_on`, keep the text in its original language (en or fr), and run `cd backend && uv run pytest tests/eval`. Prefer postings that list their requirements explicitly.

## The relevance labels

**Who wrote them:** Claude Code, following the same approach as the skill labels (D-036): written before any system was run on the profiles or postings, from reading the profile and the posting, each with its reason. See T-237.

**What "relevant" means.** A pair is `relevant` when a careful recruiter would shortlist the profile for the posting:
1. **Every required skill is backed by the profile** at least as a claim, and the core of the role (the stack the posting is about) is shown by concrete work: an experience, a project, or an owned repo. "Nice to have" items never decide.
2. **The level fits:** a student posting for students at the right year, a junior job for a graduate or someone with the experience it asks for (internships count when the posting says so).
3. The language of the posting is **not** a criterion: an English CV can be relevant to a French posting.

Otherwise it is `not relevant`. A missing required skill ("requires Swift; the profile has none"), a near-miss on the core stack ("requires React; the profile works with Vue.js"), a "want to learn" ("only wants to learn Unreal") or a level mismatch ("aimed at second-year students; the profile has a year of experience") makes a pair not relevant.

**Which pairs:** every profile has at least one relevant and one not-relevant pair (a test checks this), and the not-relevant ones include near-misses, not only obviously unrelated postings, so a matcher can't score well by comparing job areas.

**Format:**
```json
{"profile_id": "p08", "posting_id": "o11", "relevant": false,
 "reason": "Requires Swift and SwiftUI; the profile builds iOS apps with Flutter, not Swift."}
```

Change a label only with a reason in the commit message, and never to make a system's score look better.
