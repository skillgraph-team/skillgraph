# Results: System C (multi-agent)

Written by `python -m eval.run --system multi` over 17 profiles (`multi-1`). Models: gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

Answered by: gemini:gemini-3.5-flash-lite 232, ollama:qwen2.5:7b 290 (LLM calls per `provider:model`).

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 91 % | 98 % | 94 % | 89 % | 87 % |
| English CVs | 162 | 90 % | 99 % | 94 % | 88 % | 87 % |
| French CVs | 81 | 94 % | 96 % | 95 % | 92 % | 88 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 17 | 94 % | 85 % | 22 | 100 % |
| English CVs | 11 | 100 % | 91 % | 17 | 100 % |
| French CVs | 6 | 83 % | 75 % | 5 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (34/34 jobs) | 4 % (9/212 steps) | 3533.5 s (207.9 s a profile) | 522 | 1257251 / 119146 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 17 | 17 | 106.9 | 18.6 | 39046.2 |
| matching | 17 | 17 | 100.9 | 12.1 | 41918.4 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 51 | 3 | 4 | 13972.8 | 33.6 |

System B makes one agent step per posting by design (D-037), so System C's overhead is its row minus System B's.

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 88 % | 100 % | 94 % | 95 % | 95 % |
| p02 | 17 | 94 % | 100 % | 97 % | 82 % | 88 % |
| p03 | 17 | 85 % | 100 % | 92 % | 94 % | 94 % |
| p04 | 14 | 100 % | 93 % | 96 % | 92 % | 100 % |
| p05 | 19 | 100 % | 100 % | 100 % | 95 % | 95 % |
| p06 | 15 | 83 % | 100 % | 91 % | 80 % | 80 % |
| p07 | 18 | 86 % | 100 % | 92 % | 94 % | 89 % |
| p08 | 9 | 82 % | 100 % | 90 % | 89 % | 89 % |
| p09 | 13 | 100 % | 100 % | 100 % | 69 % | 54 % |
| p10 | 6 | 100 % | 83 % | 91 % | 100 % | 100 % |
| p11 | 12 | 80 % | 100 % | 89 % | 75 % | 67 % |
| p12 | 13 | 87 % | 100 % | 93 % | 77 % | 77 % |
| p13 | 16 | 94 % | 94 % | 94 % | 87 % | 87 % |
| p14 | 7 | 100 % | 71 % | 83 % | 100 % | 100 % |
| p15 | 19 | 100 % | 100 % | 100 % | 100 % | 89 % |
| p16 | 9 | 82 % | 100 % | 90 % | 100 % | 100 % |
| p17 | 17 | 100 % | 100 % | 100 % | 94 % | 88 % |

### What it got wrong

- **p01**: wrong: api-design, identity-access-management, unit-testing; wrong status: backend-development: claimed → unverified
- **p02**: wrong: data-visualization; wrong status: data-analysis: claimed → demonstrated, data-science: claimed → unverified, machine-learning: demonstrated → unverified
- **p03**: wrong: api-design, rest-api, testing; wrong status: web-development: claimed → unverified
- **p04**: missed: mobile-development; wrong status: kotlin: claimed → unverified
- **p05**: wrong status: software-engineering: unverified → claimed
- **p06**: wrong: dotnet, llms, mlops; wrong status: artificial-intelligence: claimed → unverified, computer-vision: demonstrated → unverified, nlp: demonstrated → unverified
- **p07**: wrong: containerization, infrastructure-as-code, unit-testing; wrong status: devops: claimed → unverified
- **p08**: wrong: cloud-computing, identity-access-management; wrong status: mobile-development: claimed → unverified
- **p09**: wrong status: cybersecurity: claimed → unverified, it-support: claimed → demonstrated, penetration-testing: claimed → unverified, siem: unverified → claimed
- **p10**: missed: embedded-systems
- **p11**: wrong: api-design, rest-api, unit-testing; wrong status: sql: unverified → claimed, test-automation: unverified → demonstrated, testing: claimed → demonstrated
- **p12**: wrong: identity-access-management, unit-testing; wrong status: english: unverified → claimed, javascript: unverified → claimed, web-development: unverified → demonstrated
- **p13**: missed: data-visualization; wrong: tableau; wrong status: big-data: claimed → unverified, data-engineering: unverified → demonstrated
- **p14**: missed: it-support, networking
- **p15**: nothing
- **p16**: wrong: c, ui-ux-design
- **p17**: wrong status: hibernate: claimed → demonstrated

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o31 ✓ strong, o01 ✓ strong, o05 ✗ weak |
| p02 | en | o02 ✓ strong, o25 ✓ partial, o05 ✗ weak |
| p03 | en | o26 ✓ strong, o03 ✓ strong, o13 ✗ partial |
| p04 | en | o33 ✓ strong, o01 ✗ weak, o04 ✗ weak |
| p05 | en | o04 ✓ strong, o24 ✓ partial, o33 ✗ partial |
| p06 | en | o05 ✓ strong, o18 ✓ strong, o02 ✗ weak |
| p07 | en | o17 ✓ strong, o06 ✓ strong, o27 ✓ strong |
| p08 | en | o07 ✓ partial, o15 ✗ weak, o11 ✗ weak |
| p09 | en | o28 ✓ strong, o08 ✓ partial, o03 ✗ weak |
| p10 | en | o32 ✓ strong, o09 ✓ strong, o14 ✗ weak |
| p11 | en | o30 ✓ strong, o10 ✓ strong, o01 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ partial, o21 ✗ weak |
| p13 | fr | o12 ✓ strong, o21 ✓ partial, o25 ✗ partial |
| p14 | fr | o08 ✗ partial, o16 ✓ partial, o23 ✓ partial |
| p15 | fr | o13 ✓ strong, o22 ✓ partial, o03 ✗ weak |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
| p17 | fr | o24 ✓ strong, o04 ✗ partial, o31 ✗ weak |
