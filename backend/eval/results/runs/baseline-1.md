# Results: System A (rules)

Written by `python -m eval.run --system baseline` over 17 profiles (`baseline-1`). Models: rules (no LLM). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 95 % | 96 % | 96 % | 76 % | 79 % |
| English CVs | 162 | 95 % | 96 % | 95 % | 83 % | 85 % |
| French CVs | 81 | 96 % | 96 % | 96 % | 62 % | 65 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 17 | 94 % | 88 % | 12 | 100 % |
| English CVs | 11 | 100 % | 91 % | 10 | 100 % |
| French CVs | 6 | 83 % | 83 % | 2 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (34/34 jobs) | – (0/0 steps) | 0.0 s (0.0 s a profile) | 0 | 0 / 0 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 17 | 17 | 0 | 0 | 0 |
| matching | 17 | 17 | 0 | 0 | 0 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 51 | 0 | 0 | 0 | 0 |

System B makes one agent step per posting by design (D-037), so System C's overhead is its row minus System B's.

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 91 % | 95 % | 93 % | 95 % | 95 % |
| p02 | 17 | 100 % | 100 % | 100 % | 82 % | 76 % |
| p03 | 17 | 89 % | 100 % | 94 % | 71 % | 71 % |
| p04 | 14 | 100 % | 86 % | 92 % | 100 % | 100 % |
| p05 | 19 | 100 % | 95 % | 97 % | 78 % | 78 % |
| p06 | 15 | 94 % | 100 % | 97 % | 80 % | 93 % |
| p07 | 18 | 100 % | 89 % | 94 % | 81 % | 88 % |
| p08 | 9 | 82 % | 100 % | 90 % | 89 % | 89 % |
| p09 | 13 | 100 % | 100 % | 100 % | 69 % | 85 % |
| p10 | 6 | 100 % | 83 % | 91 % | 100 % | 100 % |
| p11 | 12 | 92 % | 100 % | 96 % | 75 % | 75 % |
| p12 | 13 | 93 % | 100 % | 96 % | 69 % | 69 % |
| p13 | 16 | 94 % | 94 % | 94 % | 47 % | 53 % |
| p14 | 7 | 100 % | 71 % | 83 % | 60 % | 80 % |
| p15 | 19 | 100 % | 100 % | 100 % | 53 % | 53 % |
| p16 | 9 | 90 % | 100 % | 95 % | 78 % | 78 % |
| p17 | 17 | 100 % | 100 % | 100 % | 71 % | 76 % |

### What it got wrong

- **p01**: missed: debugging; wrong: api-design, identity-access-management; wrong status: programming: claimed → demonstrated
- **p02**: wrong status: data-analysis: unverified → demonstrated, power-bi: claimed → demonstrated, xgboost: claimed → demonstrated
- **p03**: wrong: api-design, testing; wrong status: backend-development: demonstrated → claimed, jest: claimed → demonstrated, node.js: demonstrated → claimed, unit-testing: claimed → demonstrated, web-development: claimed → unverified
- **p04**: missed: kotlin, mobile-development
- **p05**: missed: containerization; wrong status: code-review: claimed → demonstrated, docker: claimed → demonstrated, gitlab: claimed → demonstrated, software-engineering: unverified → claimed
- **p06**: wrong: dotnet; wrong status: artificial-intelligence: claimed → unverified, hugging-face: claimed → demonstrated, pytorch: claimed → demonstrated
- **p07**: missed: ci-cd, monitoring; wrong status: aws: claimed → demonstrated, docker: claimed → demonstrated, it-support: claimed → demonstrated
- **p08**: wrong: cloud-computing, identity-access-management; wrong status: mobile-development: claimed → unverified
- **p09**: wrong status: cryptography: claimed → demonstrated, cybersecurity: claimed → unverified, it-support: claimed → demonstrated, tcp-ip: claimed → demonstrated
- **p10**: missed: embedded-systems
- **p11**: wrong: api-design; wrong status: jira: claimed → demonstrated, test-automation: unverified → demonstrated, testing: claimed → demonstrated
- **p12**: wrong: identity-access-management; wrong status: css: claimed → demonstrated, html: claimed → demonstrated, mysql: claimed → demonstrated, web-development: unverified → demonstrated
- **p13**: missed: data-visualization; wrong: tableau; wrong status: apache-spark: claimed → demonstrated, big-data: claimed → unverified, data-engineering: claimed → demonstrated, data-warehousing: claimed → demonstrated, pandas: claimed → demonstrated, postgresql: claimed → demonstrated, power-bi: claimed → demonstrated, sql: claimed → demonstrated
- **p14**: missed: it-support, networking; wrong status: cisco: claimed → demonstrated, windows-administration: claimed → demonstrated
- **p15**: wrong status: docker: claimed → demonstrated, express: claimed → demonstrated, frontend-development: claimed → demonstrated, full-stack-development: claimed → demonstrated, mongodb: claimed → demonstrated, rest-api: claimed → demonstrated, software-engineering: claimed → unverified, unit-testing: claimed → demonstrated, websockets: claimed → demonstrated
- **p16**: wrong: ui-ux-design; wrong status: programming: claimed → demonstrated, unity: claimed → demonstrated
- **p17**: wrong status: backend-development: claimed → demonstrated, java: claimed → demonstrated, junit: claimed → demonstrated, scrum: claimed → demonstrated, unit-testing: claimed → demonstrated

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o01 ✓ strong, o31 ✓ partial, o11 ✗ weak |
| p02 | en | o25 ✓ partial, o02 ✓ partial, o05 ✗ partial |
| p03 | en | o26 ✓ strong, o03 ✓ strong, o13 ✗ partial |
| p04 | en | o33 ✓ partial, o04 ✗ weak, o01 ✗ weak |
| p05 | en | o04 ✓ strong, o24 ✓ strong, o33 ✗ partial |
| p06 | en | o05 ✓ strong, o18 ✓ partial, o02 ✗ weak |
| p07 | en | o17 ✓ strong, o06 ✓ strong, o27 ✓ strong |
| p08 | en | o07 ✓ partial, o15 ✗ weak, o11 ✗ weak |
| p09 | en | o08 ✓ partial, o28 ✓ partial, o03 ✗ weak |
| p10 | en | o09 ✓ partial, o32 ✓ partial, o14 ✗ partial |
| p11 | en | o30 ✓ strong, o10 ✓ partial, o01 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ partial, o21 ✗ weak |
| p13 | fr | o21 ✓ partial, o12 ✓ partial, o25 ✗ weak |
| p14 | fr | o23 ✓ partial, o16 ✓ partial, o08 ✗ partial |
| p15 | fr | o13 ✓ partial, o22 ✓ partial, o03 ✗ weak |
| p16 | fr | o15 ✓ strong, o14 ✗ weak, o29 ✗ weak |
| p17 | fr | o04 ✗ partial, o24 ✓ partial, o31 ✗ weak |
