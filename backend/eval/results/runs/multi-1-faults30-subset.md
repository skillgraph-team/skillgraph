# Results: System C (multi-agent)

Written by `python -m eval.run --system multi` over 6 profiles (`multi-1-faults30-subset`). Models: gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

Answered by: gemini:gemini-3.5-flash-lite 169 (LLM calls per `provider:model`).

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 87 | 88 % | 92 % | 90 % | 82 % | 84 % |
| English CVs | 58 | 89 % | 100 % | 94 % | 81 % | 81 % |
| French CVs | 29 | 85 % | 76 % | 80 % | 86 % | 91 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 6 | 100 % | 92 % | 10 | 100 % |
| English CVs | 3 | 100 % | 100 % | 5 | 100 % |
| French CVs | 3 | 100 % | 83 % | 5 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 92 % (11/12 jobs) | 12 % (9/78 steps) | 230.3 s (38.4 s a profile) | 252 | 393570 / 46889 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 6 | 5 | 21.4 | 27.5 | 36735.3 |
| matching | 6 | 6 | 17 | 14.5 | 36674.5 |

Jobs that failed or stopped: p14 profile: failed.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 18 | 3.2 | 4.8 | 12224.8 | 5.7 |

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 88 % | 100 % | 94 % | 91 % | 91 % |
| p03 | 17 | 81 % | 100 % | 89 % | 76 % | 76 % |
| p05 | 19 | 100 % | 100 % | 100 % | 74 % | 74 % |
| p12 | 13 | 81 % | 100 % | 90 % | 85 % | 92 % |
| p14 | 7 | 0 % | 0 % | 0 % | – | – |
| p16 | 9 | 90 % | 100 % | 95 % | 89 % | 89 % |

### What it got wrong

- **p01**: wrong: api-design, identity-access-management, unit-testing; wrong status: debugging: claimed → demonstrated, programming: claimed → demonstrated
- **p03**: wrong: api-design, rest-api, testing, vercel; wrong status: backend-development: demonstrated → claimed, jest: claimed → demonstrated, node.js: demonstrated → claimed, web-development: claimed → unverified
- **p05**: wrong status: code-review: claimed → demonstrated, containerization: claimed → demonstrated, docker: claimed → demonstrated, gitlab: claimed → demonstrated, software-engineering: unverified → claimed
- **p12**: wrong: database-design, identity-access-management, unit-testing; wrong status: css: claimed → demonstrated, web-development: claimed → demonstrated
- **p14**: missed: cisco, it-support, linux, networking, python, tcp-ip, windows-administration
- **p16**: wrong: ui-ux-design; wrong status: programming: claimed → demonstrated

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o31 ✓ strong, o01 ✓ strong, o05 ✗ weak |
| p03 | en | o26 ✓ strong, o03 ✓ strong, o13 ✗ weak |
| p05 | en | o04 ✓ strong, o24 ✓ partial, o33 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ strong, o21 ✗ weak |
| p14 | fr | o16 ✓ strong, o23 ✓ strong, o08 ✗ partial |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
