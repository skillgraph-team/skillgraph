# Graph-database spike (M16.5): should skill relations move to a graph database?

**Status:** run on 2026-12-11 on generated data. **Recommendation: keep PostgreSQL.** The graph-shaped queries are already milliseconds at 100× the demo size; what gets slow is code that reads one student or posting at a time, which a graph database wouldn't fix.

Last updated: 2026-12-11.

## The question
The project report (§5.4) describes SkillGraph's data as a knowledge graph (users HAVE skills, projects USE skills, internships REQUIRE skills, PostgreSQL IS A kind of SQL) and says a dedicated graph database "can be considered later if justified". Recruiter search (M14.3) and the graph view (M16.4) now exist, so we measured.

## How it was measured
`spikes/graph_database/timing.py` (results in `spikes/graph_database/results.json`):
- A throwaway database (`skillgraph_spike`, dropped afterwards) migrated like production, with the real skill list (245 skills, 258 "is a kind of" relations) and the 33 curated postings read by the rules.
- Made-up students: **demo size** is 20 students × 12 skills × 2 pieces of evidence (CV and repository), a third hidden from employers. **10×** and **100×** multiply students and postings.
- Each query through the **real code**, median of 5 runs after a warm-up, on a laptop with PostgreSQL in Docker.

| | demo (×1) | ×10 | ×100 |
|---|---|---|---|
| Students / postings | 20 / 33 | 200 / 330 | 2,000 / 3,300 |
| Skills held / evidence pieces | 240 / 480 | 2,400 / 4,800 | 24,000 / 48,000 |

## Results (milliseconds)

| Query | What it is | ×1 | ×10 | ×100 |
|---|---|---|---|---|
| `graph_view` | M16.4: one student's skills and the groups above them | 5 | 4 | **5.5** |
| `under_databases` | Students with any skill below "databases": a recursive walk down the skill list (`WITH RECURSIVE`), the typical graph query | 2 | 1 | **3** |
| `cohort_counts` | M15-style aggregate: sharing students per skill and status | 2 | 2 | **6** |
| `posting_search` | M13.6 search with one word | 27 | 142 | 1,821 |
| `candidate_search` | M14.3 recruiter search for python + sql | 79 | 654 | 5,297 |
| `rules_matching` | M7.3 one student against every posting | 234 | 959 | 12,929 |

## What the numbers say
1. **The graph-shaped work is cheap in PostgreSQL.** Walking the skill hierarchy, a student's neighbourhood in the graph and per-skill aggregates stay at a few milliseconds at 2,000 students and 48,000 evidence rows. The skill list is small (245 nodes) and changes rarely; the relations that grow (who has what, what rests on what) are one or two joins deep. That is where relational databases are strongest.
2. **The slow queries grow linearly because of how the code reads, not because of the data model.**
   - Candidate search calls the student's own skills screen code once per shared student (about 1,300 at 100×), each a few queries.
   - Rules matching reads each posting's requirements one posting at a time (3,300).
   - Posting search reads every posting into Python and filters there (T-359 already says so).

   A graph database would still need the same per-student or per-posting work, so it would be just as slow.
3. **What a switch would cost:** a second database to host (no free tier on Render, D-008), keeping two stores consistent, rewriting the services and migrations around it, and teaching the team a new query language. That's for queries that already take 3–6 ms.

## Recommendation: keep PostgreSQL
Fix the three slow paths inside PostgreSQL when real numbers call for it (the demo size is far below 10×):
- **Candidate search:** first select, in one query, the shared students who have any requested skill (or one below it) at the minimum status, then build cards only for those. Expected: from linear in all shared students to linear in matching ones.
- **Rules matching:** load all requirements in one query (grouped by posting), and skip postings that ask for none of the student's skills or skills above them.
- **Posting search:** move the text and filter matching into SQL (PostgreSQL full-text search with `unaccent`), as T-359 planned.

Revisit a graph database only if a feature needs deep, variable-length paths across users ("students who share three skills with people hired at…"), and even then try `WITH RECURSIVE` first: it already handles the hierarchy in 3 ms.

## Limits of this spike
- Generated students have random skills; real profiles cluster (many Python, few Rust), which makes "students with this skill" sets bigger for common skills.
- One laptop, PostgreSQL in Docker; the online host (Render, D-008) is slower, so absolute numbers would be higher there. The comparison between query kinds holds.
- Cohort analytics (M15.3) doesn't exist yet; `cohort_counts` is a stand-in for its likely heaviest query.
