---
name: finish-slice
description: 'Use when the user says a slice is done, asks for a PR, or work on a slice is finished: run the checks, check Done when, techlog entries, USER_GUIDE, commit or PR (Rasen pushes to main with an issue comment), and the final report.'
---

# Finishing a slice

**Finishing** (the user says it's done or asks for a PR):
1. Run every check that applies (Commands below) and show real output. Go through "Done when" item by item and say how each is shown. Anything users see: present in en, fr and ar, and works right-to-left.
2. Diff too big to review in one sitting (~400+ lines outside generated files)? Say so and propose a split.
3. Add every non-obvious technical choice the slice made (library, file layout, pattern, default value, workaround) to the technical choices log, `docs/techlog/M<n>.md` (format: `docs/techlog/README.md`): one T-numbered entry each with what, why and where, 3 lines max. Rasen wants no black boxes. Update CLAUDE.md only if commands, architecture or conventions changed. If the slice changes anything a user sees or does, update `docs/USER_GUIDE.md` in the same commit (new section, move the feature out of "Coming later", update the "Last updated" line).
4. Who merges depends on who is working (D-016; check `gh api user --jq .login`):
   - **Rasen (`rimRasen`)**: no PR. Work on `main` (skip the branch in Starting step 3), commit `<ID>: <summary>` with `Closes #<issue>` in the body, and push to `main`. Then post a comment on the issue with the plain-language **Review guide** and **How to test it manually** (no Handoff for Rasen, to save tokens), as the record of what changed and how to try it.
   - **Anyone else**: commit `<ID>: <summary>`, push the branch, and open the PR with `.github/pull_request_template.md` filled in, including `Closes #<issue>`, a plain-language **Review guide** (which files matter, what each change does, every concept a non-author needs), **How to test it manually**, and a **Handoff** a fresh session could continue from. Rasen reviews and merges it.
5. Report: what changed and why, what to review closely, what's unsure or untested, out-of-scope ideas, and the next 1–3 unblocked slices with a recommendation.
