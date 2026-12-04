# Results: System C (multi-agent)

Written by `python -m eval.run --system multi` over 17 profiles (`multi-2`). Models: gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

Answered by: gemini:gemini-3.5-flash-lite 270, ollama:qwen2.5:7b 231 (LLM calls per `provider:model`).

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 91 % | 98 % | 94 % | 89 % | 87 % |
| English CVs | 162 | 92 % | 98 % | 95 % | 88 % | 85 % |
| French CVs | 81 | 90 % | 99 % | 94 % | 92 % | 91 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 17 | 100 % | 85 % | 23 | 91 % |
| English CVs | 11 | 100 % | 86 % | 13 | 92 % |
| French CVs | 6 | 100 % | 83 % | 10 | 90 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (34/34 jobs) | 3 % (7/214 steps) | 4174.7 s (245.6 s a profile) | 501 | 1178201 / 118946 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 17 | 17 | 139.7 | 18 | 37545.1 |
| matching | 17 | 17 | 105.9 | 11.5 | 38757.7 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 51 | 3.1 | 3.8 | 12919.2 | 35.3 |

System B makes one agent step per posting by design (D-037), so System C's overhead is its row minus System B's.

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 91 % | 95 % | 93 % | 90 % | 90 % |
| p02 | 17 | 100 % | 100 % | 100 % | 76 % | 76 % |
| p03 | 17 | 89 % | 100 % | 94 % | 82 % | 76 % |
| p04 | 14 | 100 % | 86 % | 92 % | 100 % | 100 % |
| p05 | 19 | 100 % | 95 % | 97 % | 94 % | 89 % |
| p06 | 15 | 88 % | 100 % | 94 % | 73 % | 87 % |
| p07 | 18 | 90 % | 100 % | 95 % | 89 % | 83 % |
| p08 | 9 | 82 % | 100 % | 90 % | 89 % | 89 % |
| p09 | 13 | 93 % | 100 % | 96 % | 92 % | 77 % |
| p10 | 6 | 100 % | 100 % | 100 % | 83 % | 83 % |
| p11 | 12 | 80 % | 100 % | 89 % | 100 % | 92 % |
| p12 | 13 | 87 % | 100 % | 93 % | 85 % | 92 % |
| p13 | 16 | 84 % | 100 % | 91 % | 88 % | 94 % |
| p14 | 7 | 86 % | 86 % | 86 % | 100 % | 83 % |
| p15 | 19 | 100 % | 100 % | 100 % | 95 % | 84 % |
| p16 | 9 | 90 % | 100 % | 95 % | 100 % | 100 % |
| p17 | 17 | 89 % | 100 % | 94 % | 94 % | 94 % |

### What it got wrong

- **p01**: missed: debugging; wrong: api-design, identity-access-management; wrong status: docker: unverified → claimed, programming: claimed → demonstrated
- **p02**: wrong status: data-analysis: unverified → demonstrated, excel: unverified → claimed, matplotlib: unverified → claimed, numpy: unverified → claimed
- **p03**: wrong: api-design, testing; wrong status: accessibility: unverified → claimed, html: unverified → claimed, node.js: demonstrated → claimed
- **p04**: missed: kotlin, mobile-development
- **p05**: missed: containerization; wrong status: software-engineering: unverified → claimed
- **p06**: wrong: dotnet, machine-learning; wrong status: artificial-intelligence: claimed → unverified, docker: unverified → claimed, hugging-face: claimed → demonstrated, pytorch: claimed → demonstrated
- **p07**: wrong: containerization, infrastructure-as-code; wrong status: devops: claimed → unverified, it-support: claimed → demonstrated
- **p08**: wrong: cloud-computing, identity-access-management; wrong status: mobile-development: claimed → unverified
- **p09**: wrong: network-security; wrong status: cybersecurity: claimed → unverified
- **p10**: wrong status: embedded-systems: claimed → unverified
- **p11**: wrong: api-design, rest-api, scrum
- **p12**: wrong: identity-access-management, unit-testing; wrong status: backend-development: claimed → unverified, web-development: claimed → demonstrated
- **p13**: wrong: etl, tableau, web-scraping; wrong status: big-data: claimed → unverified, data-engineering: claimed → demonstrated
- **p14**: missed: it-support; wrong: identity-access-management
- **p15**: wrong status: software-engineering: claimed → unverified
- **p16**: wrong: ui-ux-design
- **p17**: wrong: debugging, orm; wrong status: hibernate: claimed → demonstrated

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o01 ✓ strong, o31 ✓ partial, o05 ✗ weak |
| p02 | en | o02 ✓ strong, o25 ✓ partial, o05 ✗ weak |
| p03 | en | o26 ✓ strong, o03 ✓ partial, o13 ✗ partial |
| p04 | en | o33 ✓ partial, o01 ✗ partial, o04 ✗ weak |
| p05 | en | o04 ✓ strong, o33 ✗ strong, o24 ✓ partial |
| p06 | en | o05 ✓ strong, o18 ✓ partial, o02 ✗ partial |
| p07 | en | o06 ✓ strong, o17 ✓ strong, o27 ✓ strong |
| p08 | en | o07 ✓ partial, o15 ✗ weak, o11 ✗ weak |
| p09 | en | o08 ✓ strong, o28 ✓ partial, o03 ✗ weak |
| p10 | en | o09 ✓ strong, o32 ✓ strong, o14 ✗ weak |
| p11 | en | o30 ✓ strong, o10 ✓ partial, o01 ✗ weak |
| p12 | fr | o20 ✓ strong, o19 ✓ strong, o21 ✗ weak |
| p13 | fr | o21 ✓ strong, o12 ✓ strong, o25 ✗ partial |
| p14 | fr | o16 ✓ strong, o23 ✓ strong, o08 ✗ partial |
| p15 | fr | o13 ✓ strong, o22 ✓ partial, o03 ✗ weak |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
| p17 | fr | o24 ✓ strong, o04 ✗ strong, o31 ✗ weak |
