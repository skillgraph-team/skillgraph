# Reading code (M18.6): agents

10 made-up students, 89 expected skills, 54 of them demonstrated by the repos. Written by the same author as the rules: see `eval/data/code_repos/README.md`.

22 LLM calls, 143.0 s without the pacing, answered by {'gemini:gemini-3.5-flash-lite': 16}. "Without code" is judged by the rules: without code only facts are left (shares, packages, README), and the agents can't judge those otherwise.

Run again because the model's provider was down: c04.

| | Without code | With code |
|---|---|---|
| Expected skills found (recall) | 0.719 | 0.933 |
| Demonstrated skills recognised as demonstrated | 13 of 54 | 49 of 54 |
| Judged right (`supports` or `weak`), of the labelled skills found | 0.688 | 0.964 |
| Called demonstrated when they shouldn't be | 0 | 2 |
| Skills found that no label expects | 0 | 0 |
| Forbidden skills found | 0 | 0 |

## With code, per student

| Student | Found | Missed | Misjudged | Wrong | Forbidden |
|---|---|---|---|---|---|
| c01 (en) | 10 of 10 |  |  |  |  |
| c02 (fr) | 11 of 11 |  | angular (supports, expected weak), tailwind-css (weak, expected supports) |  |  |
| c03 (en) | 7 of 8 | kafka |  |  |  |
| c04 (fr) | 7 of 9 | redis, sql |  |  |  |
| c05 (en) | 9 of 9 |  |  |  |  |
| c06 (fr) | 8 of 10 | ec2, s3 |  |  |  |
| c07 (en) | 10 of 10 |  |  |  |  |
| c08 (en) | 5 of 5 |  |  |  |  |
| c09 (en) | 7 of 7 |  | django (supports, expected weak) |  |  |
| c10 (fr) | 9 of 10 | sql-server |  |  |  |

Broad skills found without a label, not scored: ci-cd (supports), ci-cd (weak), orm (supports), unit-testing (supports).
