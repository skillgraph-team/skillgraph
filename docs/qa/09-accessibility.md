# 09 · Accessibility basics, on every screen

**Screens:** Log in, Sign up, Dashboard, Profile, Sources, Skills (and one skill open), Opportunities, one match, Report, a run page, and the status page (`/health`). Check each one in English and in Arabic at least.

| # | Check | How | Pass when |
|---|---|---|---|
| 1 | Keyboard only | Put the mouse away. **Tab** / **Shift+Tab** through the page, **Enter** / **Space** to use things, **Esc** to close | Everything can be reached and used, in a sensible order (right to left in Arabic), and nothing traps the focus. |
| 2 | Visible focus | While tabbing | You can always see where the focus is. |
| 3 | Labels | Click each field's label text, or use browser dev tools → Accessibility | Every form field has a label naming it; clicking the label focuses the field. |
| 4 | Contrast | Chrome: Lighthouse → Accessibility, or dev tools → inspect text → contrast ratio | Text contrast passes WCAG AA: 4.5:1, or 3:1 for large text. |
| 5 | Errors announced | Turn on a screen reader (Windows: Narrator, Ctrl+Win+Enter; Mac: VoiceOver, Cmd+F5) and submit a form with a mistake | The error is read out, not only shown in colour. |
| 6 | Language of the page | Dev tools → Elements → `<html>` | `lang` and `dir` match the chosen language (`ar` and `rtl` in Arabic). |
| 7 | Zoom | Zoom to 200 % | Nothing overlaps or gets cut off, and text doesn't need sideways scrolling. |

Record each screen's Lighthouse accessibility score in the log in `README.md`.
