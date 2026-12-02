# Results: System C (multi-agent)

Written by `python -m eval.run --system multi` over 17 profiles (`multi-1`). Models: qwen2.5:7b. How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 94 % | 96 % | 95 % | 86 % | 87 % |
| English CVs | 162 | 94 % | 96 % | 95 % | 83 % | 86 % |
| French CVs | 81 | 93 % | 96 % | 95 % | 91 % | 88 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 17 | 94 % | 82 % | 18 | 94 % |
| English CVs | 11 | 100 % | 86 % | 13 | 92 % |
| French CVs | 6 | 83 % | 75 % | 5 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (34/34 jobs) | 8 % (17/210 steps) | 6271.6 s (368.9 s a profile) | 563 | 1407297 / 106097 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 17 | 17 | 178.1 | 18.6 | 40359.4 |
| matching | 17 | 17 | 190.8 | 14.5 | 48663.8 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 51 | 3 | 4.8 | 16221.3 | 63.6 |

System B makes one agent step per posting by design (D-037), so System C's overhead is its row minus System B's.

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 91 % | 95 % | 93 % | 86 % | 86 % |
| p02 | 17 | 100 % | 100 % | 100 % | 76 % | 76 % |
| p03 | 17 | 89 % | 100 % | 94 % | 82 % | 76 % |
| p04 | 14 | 100 % | 86 % | 92 % | 100 % | 100 % |
| p05 | 19 | 100 % | 95 % | 97 % | 94 % | 94 % |
| p06 | 15 | 88 % | 100 % | 94 % | 73 % | 87 % |
| p07 | 18 | 94 % | 94 % | 94 % | 76 % | 82 % |
| p08 | 9 | 82 % | 100 % | 90 % | 100 % | 100 % |
| p09 | 13 | 100 % | 100 % | 100 % | 69 % | 85 % |
| p10 | 6 | 100 % | 83 % | 91 % | 100 % | 100 % |
| p11 | 12 | 92 % | 100 % | 96 % | 75 % | 75 % |
| p12 | 13 | 87 % | 100 % | 93 % | 77 % | 77 % |
| p13 | 16 | 88 % | 94 % | 91 % | 93 % | 100 % |
| p14 | 7 | 100 % | 71 % | 83 % | 100 % | 100 % |
| p15 | 19 | 100 % | 100 % | 100 % | 95 % | 84 % |
| p16 | 9 | 82 % | 100 % | 90 % | 100 % | 100 % |
| p17 | 17 | 100 % | 100 % | 100 % | 88 % | 82 % |

### What it got wrong

- **p01**: missed: debugging; wrong: api-design, identity-access-management; wrong status: docker: unverified → claimed, git: unverified → claimed, programming: claimed → demonstrated
- **p02**: wrong status: data-analysis: unverified → demonstrated, excel: unverified → claimed, matplotlib: unverified → claimed, numpy: unverified → claimed
- **p03**: wrong: api-design, testing; wrong status: accessibility: unverified → claimed, html: unverified → claimed, node.js: demonstrated → claimed
- **p04**: missed: kotlin, mobile-development
- **p05**: missed: containerization; wrong status: software-engineering: unverified → claimed
- **p06**: wrong: dotnet, machine-learning; wrong status: artificial-intelligence: claimed → unverified, docker: unverified → claimed, hugging-face: claimed → demonstrated, pytorch: claimed → demonstrated
- **p07**: missed: ci-cd; wrong: postgresql; wrong status: aws: claimed → demonstrated, cloud-computing: unverified → claimed, docker: claimed → demonstrated, it-support: claimed → demonstrated
- **p08**: wrong: cloud-computing, identity-access-management
- **p09**: wrong status: cryptography: claimed → demonstrated, it-support: claimed → demonstrated, siem: unverified → claimed, tcp-ip: claimed → demonstrated
- **p10**: missed: embedded-systems
- **p11**: wrong: api-design; wrong status: sql: unverified → claimed, test-automation: unverified → demonstrated, testing: claimed → demonstrated
- **p12**: wrong: identity-access-management, unit-testing; wrong status: english: unverified → claimed, javascript: unverified → claimed, web-development: unverified → demonstrated
- **p13**: missed: data-visualization; wrong: rest-api, tableau; wrong status: data-engineering: claimed → demonstrated
- **p14**: missed: it-support, networking
- **p15**: wrong status: software-engineering: claimed → unverified
- **p16**: wrong: c, ui-ux-design
- **p17**: wrong status: hibernate: claimed → demonstrated, java: claimed → demonstrated

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o01 ✓ strong, o31 ✓ partial, o05 ✗ weak |
| p02 | en | o02 ✓ strong, o25 ✓ partial, o05 ✗ weak |
| p03 | en | o26 ✓ strong, o03 ✓ partial, o13 ✗ partial |
| p04 | en | o33 ✓ partial, o01 ✗ partial, o04 ✗ weak |
| p05 | en | o04 ✓ strong, o33 ✗ strong, o24 ✓ partial |
| p06 | en | o05 ✓ strong, o18 ✓ partial, o02 ✗ partial |
| p07 | en | o27 ✓ strong, o06 ✓ strong, o17 ✓ partial |
| p08 | en | o07 ✓ partial, o11 ✗ partial, o15 ✗ weak |
| p09 | en | o28 ✓ strong, o08 ✓ partial, o03 ✗ weak |
| p10 | en | o32 ✓ strong, o09 ✓ strong, o14 ✗ weak |
| p11 | en | o30 ✓ strong, o10 ✓ strong, o01 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ partial, o21 ✗ weak |
| p13 | fr | o12 ✓ strong, o21 ✓ partial, o25 ✗ partial |
| p14 | fr | o08 ✗ partial, o16 ✓ partial, o23 ✓ partial |
| p15 | fr | o13 ✓ strong, o22 ✓ partial, o03 ✗ weak |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
| p17 | fr | o24 ✓ strong, o04 ✗ partial, o31 ✗ weak |
