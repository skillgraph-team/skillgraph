---
name: review-pr
description: 'Use when the user asks to review a pull request ("review PR 12"): read the diff, run the checks, judge it against the slice''s Done when, and report a verdict.'
---

# Reviewing a PR

**Reviewing a PR** ("review PR 12"): `gh pr view` and `gh pr diff`, check it out, run the checks and `gh pr checks`. Review against its slice's "Done when", the architecture rules, the three-language rules, and tests that were bent to pass. Report a blunt verdict with must-fix items (file and line) separate from suggestions. Post a review only after the user confirms.
