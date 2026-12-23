# Reading code (M18.6): agents

12 made-up students, 98 expected skills, 68 of them demonstrated by the repos. Labelled by an AI author who hadn't seen the finder, before any run: see `eval/data/code_repos_heldout/README.md`.

23 LLM calls, 135.8 s without the pacing, answered by {'gemini:gemini-3.5-flash-lite': 17}. "Without code" is judged by the rules: without code only facts are left (shares, packages, README), and the agents can't judge those otherwise.

| | Without code | With code |
|---|---|---|
| Expected skills found (recall) | 0.531 | 0.898 |
| Demonstrated skills recognised as demonstrated | 18 of 68 | 59 of 68 |
| Judged right (`supports` or `weak`), of the labelled skills found | 0.717 | 0.966 |
| Called demonstrated when they shouldn't be | 0 | 6 |
| Skills found that no label expects | 1 | 3 |
| Forbidden skills found | 0 | 0 |

## With code, per student

| Student | Found | Missed | Misjudged | Wrong | Forbidden |
|---|---|---|---|---|---|
| ch01 (fr) | 8 of 8 |  |  |  |  |
| ch02 (en) | 8 of 8 |  |  |  |  |
| ch03 (en) | 11 of 11 |  | junit (supports, expected weak) |  |  |
| ch04 (en) | 7 of 8 | prometheus |  |  |  |
| ch05 (fr) | 5 of 7 | bootstrap, mysql | symfony (supports, expected weak) |  |  |
| ch06 (en) | 6 of 7 | oracle-database |  | sql (supports) |  |
| ch07 (en) | 4 of 5 | arduino |  |  |  |
| ch08 (en) | 10 of 10 |  |  |  |  |
| ch09 (fr) | 10 of 10 |  |  | typescript (supports) |  |
| ch10 (en) | 4 of 7 | apache-http-server, helm, prometheus | kubernetes (supports, expected weak) |  |  |
| ch11 (en) | 8 of 9 | dbt |  |  |  |
| ch12 (en) | 7 of 8 | neo4j |  | node.js (supports) |  |

Broad skills found without a label, not scored: ci-cd (supports), ci-cd (weak), rest-api (weak), unit-testing (supports), unit-testing (weak).
