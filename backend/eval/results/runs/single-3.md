# Results: System B (one agent)

Written by `python -m eval.run --system single` over 17 profiles (`single-3`). Models: gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b). How scores are computed: `eval/scoring.py`, `eval/jobs.py`.

Answered by: gemini:gemini-3.5-flash-lite 80, ollama:qwen2.5:7b 2 (LLM calls per `provider:model`).

## Skills found (the profile job)

Not run: System B has no profile step of its own (D-037, D-038). In the app it uses the profile System C's agents build, so its numbers here are System C's.

## Matching (the "Find internships" job)

Each profile's labeled postings (3 or 4), ranked from the same rules profile for every system (D-038). Precision@k: of the top k, the share labeled relevant. Strong precision: of the ranked postings called `strong`, the share relevant.

| | Profiles | Precision@1 | Precision@2 | Called strong | Strong precision |
|---|---|---|---|---|---|
| **All** | 17 | 100 % | 88 % | 15 | 100 % |
| English CVs | 11 | 100 % | 91 % | 8 | 100 % |
| French CVs | 6 | 100 % | 83 % | 7 | 100 % |
| Arabic CVs | no Arabic CVs or postings to score (D-030: Arabic is interface-only) | | | | |

## Completion, failures, time and cost

| Completion rate | Failure rate (agent steps) | Time | LLM calls | Tokens in / out | Money |
|---|---|---|---|---|---|
| 100 % (17/17 jobs) | 0 % (0/51 steps) | 752.8 s (44.3 s a profile) | 82 | 1141553 / 107293 | $0.00 |

| Job | Runs | Completed | Seconds a run | LLM calls a run | Tokens a run |
|---|---|---|---|---|---|
| matching | 17 | 17 | 44.3 | 4.8 | 73461.5 |

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| Postings matched | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| 51 | 1 | 1.6 | 24487.2 | 14.8 |

System B makes one agent step per posting by design (D-037), so System C's overhead is its row minus System B's.

## Matching, per profile

| Profile | Language | Ranked (✓ relevant, ✗ not), with the system's category |
|---|---|---|
| p01 | en | o01 ✓ strong, o31 ✓ partial, o11 ✗ weak |
| p02 | en | o25 ✓ partial, o02 ✓ partial, o05 ✗ partial |
| p03 | en | o26 ✓ strong, o03 ✓ partial, o13 ✗ partial |
| p04 | en | o33 ✓ strong, o04 ✗ weak, o01 ✗ weak |
| p05 | en | o24 ✓ strong, o04 ✓ partial, o33 ✗ partial |
| p06 | en | o05 ✓ strong, o18 ✓ partial, o02 ✗ partial |
| p07 | en | o17 ✓ partial, o06 ✓ partial, o27 ✓ partial |
| p08 | en | o07 ✓ partial, o15 ✗ weak, o11 ✗ weak |
| p09 | en | o08 ✓ strong, o28 ✓ strong, o03 ✗ weak |
| p10 | en | o09 ✓ partial, o32 ✓ partial, o14 ✗ partial |
| p11 | en | o30 ✓ strong, o10 ✓ partial, o01 ✗ partial |
| p12 | fr | o20 ✓ strong, o19 ✓ partial, o21 ✗ weak |
| p13 | fr | o21 ✓ strong, o12 ✓ partial, o25 ✗ partial |
| p14 | fr | o16 ✓ strong, o23 ✓ strong, o08 ✗ partial |
| p15 | fr | o13 ✓ strong, o22 ✓ partial, o03 ✗ partial |
| p16 | fr | o15 ✓ strong, o14 ✗ partial, o29 ✗ weak |
| p17 | fr | o24 ✓ strong, o04 ✗ partial, o31 ✗ partial |
