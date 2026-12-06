# Quiz question bank

One JSON file per skill, named after the skill's id in `app/skills/data/skills.csv`
(`python.json`, `rest-api.json`). Rules for quizzes: `docs/design/assessments.md` (D-020).

- **Check the files** (no database): `cd backend && uv run python -m app.assessments.bank --check`.
  `tests/assessments/test_bank_data.py` runs the same check, so a broken file fails the tests.
- **Load them** into the database (after the skill list): `cd backend && uv run python -m app.assessments.bank`.
  Safe to repeat. The Docker start script runs it on every deploy.

## The format

```json
{
  "skill_id": "python",
  "questions": [
    {
      "id": "python-001",
      "difficulty": "easy",
      "answer": 0,
      "en": {"prompt": "What does `len([1, 2, 3])` return?", "options": ["3", "2", "6", "An error"], "explanation": "..."},
      "fr": {"prompt": "Que renvoie `len([1, 2, 3])` ?", "options": ["3", "2", "6", "Une erreur"], "explanation": "..."}
    }
  ]
}
```

- `id`: `<skill_id>-<3 digits>`, unique, and **never changed or reused**. The database id
  is derived from it (T-334), so attempts keep pointing at the right question. To retire
  a question, delete it from the file (refused while an attempt has drawn it).
- `difficulty`: `easy`, `medium` or `hard`. A quiz draws 2 of each, so a skill needs at
  least 2 per level and at least 8 questions in total. The first bank has 9 (3 per level),
  so two attempts usually see different questions.
- `answer`: the 0-based position of the right option. It's the same in both languages, so
  the options must be in the **same order** in `en` and `fr`.
- `en` and `fr`: both required (D-020: assessment content is English and French only, no
  Arabic). Same number of options (2 to 6), no two options alike.
- **Text:** code goes between backticks (`` `x` ``, or ```` ``` ```` blocks with line
  breaks `\n`); everything else is plain text. French uses the narrow no-break space
  (U+202F) before `? ! : ;` and `%`, like the interface.

## Writing good questions

- **Original questions only.** Never copy from question banks, courses or certification exams.
- One clearly right answer. Wrong options should be plausible mistakes, not jokes. Avoid
  "all of the above" and "none of the above".
- The **explanation teaches the idea** and is shown after the attempt. Don't write "the
  answer is B": the screen never says which option was right (T-327), and options are
  mixed between questions.
- Spread the right answer over the positions (a test checks no position holds 40 % or more).
- Test understanding, not trivia: a version number or an obscure flag isn't a skill.

## Questions drafted by the Assessment Agent

New questions can also be drafted by the Assessment Agent (M11.9): `uv run python -m app.assessments.review draft ...`. They're saved in the database as `pending` and are never used until a reviewer approves them with the same command. They follow the same content rules as these files.

## Review status

The first 180 questions (20 skills × 9) were written by Claude on 2026-12-05 and checked
by the automated check only. **Not yet reviewed by people** (decided by Rasen, M11.3): a
second member who knows each skill must check the answers, and a fluent speaker the
French. Until then, treat a pass as provisional.

## Which skills

The 20 skills that the most curated postings ask for (rules extraction, 33 postings, on
2026-12-05): the 18 asked for by 4 or more postings, then `bash` and `java` among those
asked for by 3 (most "required" first, then alphabetical). `communication` was skipped:
a soft skill can't be tested fairly with multiple choice.
