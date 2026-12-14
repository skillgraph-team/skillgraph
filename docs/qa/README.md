# Manual test scripts (M9.5)

Step-by-step scripts for every user journey, to run by hand in a browser. The automated tests already check the logic: backend `pytest`, frontend `npm test`, and the end-to-end journey test of M8.6. These scripts catch what they miss: confusing screens, odd inputs, layout breaking in Arabic, keyboard and screen-reader problems.

## How to run a script

1. Start the app (USER_GUIDE section 1): `docker compose up -d db`, then the backend and the frontend. Load the skill list and the postings once (CLAUDE.md, Commands).
2. The AI steps (**Rebuild with the AI agents**, **Ask the AI agents**, **Find internships**) need a model in the backend: `LLM_MODE=live` and Ollama running (or a Gemini key).
3. Run each script **three times: in English, in French and in Arabic** (Language menu). Use a fresh account for each language (e.g. `qa-en-1@example.com`), so one run doesn't affect the next.
4. Use made-up data only. The test profiles in `backend/eval/data/profiles/` give CV text you can paste into a Word file. Never a real person's CV.
5. Tick each step in a copy of the script, or note what went wrong.

**In every language, also check on every screen:**
- No English is left in the French or Arabic interface. Quotes from the CV stay in their own language: that's expected.
- Arabic reads right to left: the menu on the left, text aligned right, arrows pointing the right way, and mixed text such as "Python و Docker" in the right order.
- Numbers and dates are readable and use the digits 0–9.

## The scripts

| Script | Journey | USER_GUIDE |
|---|---|---|
| [01-sign-up.md](01-sign-up.md) | Create an account, log in, log out, wrong inputs | §3 |
| [02-cv-upload.md](02-cv-upload.md) | Upload a CV, including bad files | §6 |
| [03-github.md](03-github.md) | GitHub consent, import, withdraw, an empty account | §6 |
| [04-profile.md](04-profile.md) | Profile entries, password change | §5 |
| [05-skills.md](05-skills.md) | Build the profile with the rules and with the agents; evidence | §8, §9 |
| [06-matches.md](06-matches.md) | Opportunities and one match, rules and agents | §10 |
| [07-report.md](07-report.md) | Find internships: the report, gaps, next steps, print | §11 |
| [08-deletion.md](08-deletion.md) | Delete sources, withdraw GitHub, delete the account | §6, §12 |
| [09-accessibility.md](09-accessibility.md) | Keyboard, focus, labels, contrast, announced errors, on every screen | – |
| [10-phone-and-accessibility.md](10-phone-and-accessibility.md) | M16.6: what is checked automatically, what was fixed for phones, and the per-screen list | – |

## When something is wrong

File a **Bug** issue (GitHub → Issues → New → Bug) for each problem, with:
- the script and step number, the language and the browser;
- the steps to reproduce, what you expected and what happened;
- a screenshot if it's about layout or text.

One problem per issue. Then note the issue number in the log below.

## Log

| Date | Who | Script | Languages | Result (pass, or bug numbers) |
|---|---|---|---|---|
| 2026-12-14 | Claude (for Rasen) | 10 (phone and accessibility, by hand) | en, ar | Pass after CSS fixes (skill graph, match rows, quote marks); screen reader not done |
| 2026-12-14 | Claude (for Rasen) | New screens (M12.8): display name, certificate, portfolio consent and withdrawal, weekly update, profile updates, activation code | en, ar | Pass; screenshots in `screenshots/m12.8/`. The certificate rules also read the name and issuer lines (a "C" skill from "Student C", Software testing from "QA") |
