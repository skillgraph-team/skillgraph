# Simulated students (M18.9): agents, second run, after the fixes (2026-12-24)

18 made-up students whose real skills were fixed before their CV was written: see `eval/data/students/README.md`. They are not real people. The fixes were made because of these students, so this isn't an independent test: quote the first run (`students-agents.md`).

- Skills really in their code, recognised: 93 of 128
- False claims called backed by code: 6 of 72
- False claims whose status is still *demonstrated*: 71 of 72

| Truth | Skills | Comparison results | Demonstrated |
|---|---|---|---|
| shown | 92 | backed_by_code 63, cv_only 9, not_checkable 15, not_found 4, trace_only 1 | 74 |
| hidden | 36 | code_only 30, not_found 6 | 30 |
| private | 38 | cv_only 28, not_checkable 7, not_found 3 | 34 |
| listed | 42 | cv_only 31, no_comparison 1, not_checkable 9, trace_only 1 | 1 |
| inflated | 27 | backed_by_code 6, cv_only 3, not_checkable 2, trace_only 16 | 26 |
| invented | 27 | cv_only 18, not_checkable 9 | 27 |
| teammates | 18 | cv_only 1, trace_only 17 | 18 |
