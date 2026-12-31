# Milestones and slices

The whole project as a list of small, self-contained pieces of work.

- A **milestone** is a stage of the project with a demo at the end.
- A **slice** is one piece of work: one GitHub issue, one branch, one pull request. Anyone can take any slice whose `depends` are done, with whatever tool they use (Claude Code, the Claude chatbot, or by hand). See README "How we work".
- Weeks are targets for a 14-week semester. Milestones overlap on purpose.
- Unfamiliar word? See [GLOSSARY.md](GLOSSARY.md).
- **Three languages.** SkillGraph works in English, French and Arabic (Arabic is right-to-left). Rules: `docs/design/localization.md` (M2.8). Any slice that adds text users see adds it in all three languages, and any screen is checked in Arabic before it counts as done. One exception: assessment content (questions, tasks, their explanations) is in English and French only (D-020); the screens around it are in all three.

**MVP and beyond.** M0–M10 build the MVP and the graded deliverables (evaluation, deployed demo, report, presentation). M11–M16 build the rest of the product described in `docs/PROJECT_REPORT.md`: assessments, more evidence sources, opportunities at scale, the recruiter side, institutions, and the business layer. They are full milestones, not extras.
- **They run alongside M7–M10, not after them.** Their week ranges overlap on purpose. Start a slice when its `depends` are done and someone is free.
- **They never block the graded work.** No slice in M9 (evaluation) or M10 (deploy and demo) depends on them. If time runs short, the evaluation and the presentation still happen, and the presentation shows whatever of M11–M16 is merged.
- **Numbers are ids, not order.** M11 isn't "after M10"; the weeks and `depends` give the order.
- **Each of them starts with a decision or contract slice.** Do that one first; the rest build on it.
- **Software engineering first (D-032).** The first version of SkillGraph, M0–M16, is for software engineering students and internships. M17 expands it to mathematics, biology and more fields. M17 is optional: it starts only after the core project is done, and nothing depends on it.
- **New personal data is deleted with the account.** Any slice that adds a table holding a user's data (attempts, history, notifications, visibility, contact requests, institution links) makes it cascade from `users` and adds it to `tests/db/test_delete_user.py`, so account deletion (M3.9) keeps removing everything.

Every slice answers five questions:
- **Goal:** what exists when it's done.
- **Why:** why the project needs it and what it unblocks.
- **Read first:** what to read or know before starting.
- **Tasks:** the steps.
- **Done when:** how anyone can check it's finished.

**Format rules** (`scripts/github_setup.py` turns this file into GitHub issues, so keep them):
- Milestone: `## M<n> · <title>`, then `<!-- weeks: a-b -->`, then its goal and demo.
- Slice: `### M<n>.<k> · <title>`, then one line of tags: `` `area:…` `size:S|M|L` `depends:…` `` and optionally `` `contract:yes` ``, then the five sections above.
- Areas: infra, backend, frontend, agents, ai, data, eval, research, docs.
- Size: S = a few hours, M = about a day, L = several days (split it if it grows).
- `contract:yes` means the slice defines something everyone else builds on. Rasen approves it, and later changes need the contract owner's approval (D-018).

---

## The milestones

Each milestone and its slices are in `docs/milestones/M<n>.md` (the text that used to be here, unchanged). `scripts/github_setup.py` reads those files. Find a slice with `grep -n '### M11.6' docs/milestones/M11.md`.

- [M0 · Foundation](milestones/M0.md) (7 slices)
- [M1 · Validation and ground truth](milestones/M1.md) (7 slices)
- [M2 · Contracts and the risky spike](milestones/M2.md) (8 slices)
- [M3 · Core platform](milestones/M3.md) (10 slices)
- [M4 · Skills and the rule-based baseline](milestones/M4.md) (11 slices)
- [M5 · Agent runtime](milestones/M5.md) (7 slices)
- [M6 · Profile and evidence agents](milestones/M6.md) (6 slices)
- [M7 · Opportunities and matching](milestones/M7.md) (7 slices)
- [M8 · Gaps, recommendations and the full workflow](milestones/M8.md) (6 slices)
- [M9 · Evaluation](milestones/M9.md) (6 slices)
- [M10 · Deploy and demo](milestones/M10.md) (8 slices)
- [M11 · Practical assessments](milestones/M11.md) (12 slices)
- [M12 · More evidence sources and a living profile](milestones/M12.md) (9 slices)
- [M13 · Opportunities at scale](milestones/M13.md) (11 slices)
- [M14 · Recruiter side](milestones/M14.md) (8 slices)
- [M15 · Universities and training organizations](milestones/M15.md) (6 slices)
- [M16 · Product: plans, skill graph and polish](milestones/M16.md) (8 slices)
- [M17 · Skills beyond software (optional)](milestones/M17.md) (6 slices)
- [M18 · The CV checked against the code](milestones/M18.md) (8 slices)
- [M19 · Your next commit](milestones/M19.md) (3 slices)
- [M20 · More to see in the graph](milestones/M20.md) (3 slices)
- [M21 · Roles you fit](milestones/M21.md) (1 slice)
- [M22 · A wider skill list](milestones/M22.md) (2 slices)
