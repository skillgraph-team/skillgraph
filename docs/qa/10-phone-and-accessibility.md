# 10 · Phone and accessibility pass (M16.6)

_Done 2026-12-13 by Claude Code. Automated checks run with every `npm test`; the hand checks below are still for a person (M9.5 hasn't run yet, so there were no earlier findings to start from)._

## What is checked automatically, on every screen

| Check | How | Result |
|---|---|---|
| Labels, button and link names, headings, landmarks, ARIA, list and table structure | axe-core on each screen below, in English and Arabic (`frontend/src/a11y.test.tsx`; a control case proves the check catches a missing label) | **Pass**: no violations on 18 screens × 2 languages |
| `lang` and `dir` on `<html>` | the language tests (`i18n.test.ts`, each page's Arabic test) | **Pass** (`ar` / `rtl` in Arabic) |
| Colour contrast of every text/background pair the shared classes use | `frontend/src/styles/contrast.test.ts` reads `tokens.css`: text 4.5:1, focus ring, field borders and charts 3:1 | **Pass** after one fix: field borders were 2.5:1, now 3.3:1 (`--color-border-strong` #9aa4b0 → #848e9a) |
| Visible focus | one rule for every element (`styles/base.css`, `:focus-visible`); nothing in the CSS removes outlines | **Pass** (code review) |
| Skip link | "Skip to content" is the first Tab stop (`App.tsx`) | **Pass** |
| Errors announced | the forms show errors in `role="alert"` and results in `role="status"`, which the page tests look up by those roles | **Pass** for the screens with tests |

## Phone width (360 px): what was changed

| Problem | Fix |
|---|---|
| Wide tables (run timeline, plan usage, institution tables, profile views) widened the page | they scroll sideways inside a box the keyboard can reach (`components/TableScroll.tsx`, `.table-scroll`) |
| The dashboard's cards needed 18rem, more than a 320 px phone leaves | `minmax(min(18rem, 100%), 1fr)`: one column on a phone |
| A long address, email or word could push the page sideways | `overflow-wrap: break-word` on the body |
| Already fine (code review) | the header and menu wrap (`flex-wrap`); pages use `max-inline-size` with padding reduced under 40rem; the skill graph's side panel moves under the graph under 60rem; CSS logical properties only, so Arabic mirrors |

## Per screen

✓ = passed automatically (axe in en and ar, contrast by token). **By hand** = still to check on a real phone (or the browser's device mode at 360 px) and with a screen reader, using script 09.

| Screen | axe en / ar | Tables scroll | By hand: 360 px, keyboard, screen reader |
|---|---|---|---|
| Log in, Sign up, Forgot password | ✓ / ✓ | – | to do |
| Dashboard (with recent activity and profile updates) | ✓ / ✓ | – | to do |
| Profile | ✓ / ✓ | – | to do |
| Sources (CV, GitHub, certificates, portfolio, weekly update) | ✓ / ✓ | – | to do |
| Skills, Skill graph | ✓ / ✓ | – | to do (the graph itself is a picture; the list beside it is the accessible version) |
| Opportunities, search | ✓ / ✓ | – | to do |
| Report | ✓ / ✓ | – | to do |
| Notifications, Privacy, Contact requests | ✓ / ✓ | ✓ (profile views) | to do |
| Organizations | ✓ / ✓ | – | to do |
| Plan, Profile updates | ✓ / ✓ | ✓ (plan usage) | to do |
| Run page | not in the axe list (needs a run) | ✓ (timeline) | to do |
| Status page (`/health`) | ✓ / ✓ | – | to do |

**Not automated:** the actual look at 360 px (jsdom draws nothing), screen-reader reading order, 200 % zoom. Run script 09 at 360 px for these and file a Bug issue for each problem.
