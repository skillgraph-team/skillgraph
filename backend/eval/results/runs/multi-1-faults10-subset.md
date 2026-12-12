# Results: System C (multi-agent)

Written by `python -m eval.run --system multi` over 6 profiles (`multi-1-faults10-subset`). Models: gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

Answered by: gemini:gemini-3.5-flash-lite 194, ollama:qwen2.5:7b 19 (LLM calls per `provider:model`).

## Skills found (the profile job)

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 87 | 89 % | 99 % | 93 % | 92 % | 92 % |
| English CVs | 58 | 89 % | 100 % | 94 % | 93 % | 93 % |
| French CVs | 29 | 88 % | 97 % | 92 % | 89 % | 89 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | | |

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 6 | 100 % | 92 % | 9 | 100 % |
| English CVs | 3 | 100 % | 100 % | 4 | 100 % |
| French CVs | 3 | 100 % | 83 % | 5 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (12/12 jobs) | 4 % (3/76 steps) | 674.7 s (112.5 s a profile) | 239 | 474843 / 48877 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| profile | 6 | 6 | 64 | 28 | 49002.8 |
| matching | 6 | 6 | 48.5 | 11.8 | 38283.8 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 18 | 3.1 | 3.9 | 12761.3 | 16.2 |

## Skills found, per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 88 % | 100 % | 94 % | 95 % | 95 % |
| p03 | 17 | 81 % | 100 % | 89 % | 94 % | 94 % |
| p05 | 19 | 100 % | 100 % | 100 % | 89 % | 89 % |
| p12 | 13 | 81 % | 100 % | 90 % | 77 % | 85 % |
| p14 | 7 | 100 % | 86 % | 92 % | 100 % | 83 % |
| p16 | 9 | 90 % | 100 % | 95 % | 100 % | 100 % |

### What it got wrong

- **p01**: wrong: api-design, identity-access-management, unit-testing; wrong status: backend-development: claimed → unverified
- **p03**: wrong: api-design, rest-api, testing, vercel; wrong status: backend-development: demonstrated → claimed
- **p05**: wrong status: gitlab: claimed → demonstrated, software-engineering: unverified → claimed
- **p12**: wrong: identity-access-management, unit-testing, version-control; wrong status: css: claimed → demonstrated, html: claimed → demonstrated, web-development: claimed → demonstrated
- **p14**: missed: it-support
- **p16**: wrong: ui-ux-design

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o31 ✓ strong, o01 ✓ strong, o05 ✗ weak |
| p03 | en | o26 ✓ strong, o03 ✓ partial, o13 ✗ partial |
| p05 | en | o04 ✓ strong, o24 ✓ partial, o33 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ strong, o21 ✗ weak |
| p14 | fr | o16 ✓ strong, o23 ✓ strong, o08 ✗ partial |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
