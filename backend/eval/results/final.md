# Final results: rules, one agent, several agents

Written by `python -m eval.summary` from every full run in `eval/results/runs/` (`python -m eval.run --system <system> --run N`). Each cell: **mean ± standard deviation (lowest–highest)** over the runs. How each number is computed: `eval/scoring.py`, `eval/jobs.py`; what the systems get: D-038.

| System | Runs | Dates | Models |
|---|---|---|---|
| System A (rules) | 3 | 2026-12-02 | rules (no LLM) |
| System B (one agent) | 0 | – | – |
| System C (multi-agent) | 0 | – | – |

## Skills found (the profile job)

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 95 % ± 0 (95–95) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 76 % ± 0 (76–76) | 79 % ± 0 (79–79) |
| System B (one agent) | not run yet | | | | |
| System C (multi-agent) | not run yet | | | | |

**English CVs**

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 95 % ± 0 (95–95) | 96 % ± 0 (96–96) | 95 % ± 0 (95–95) | 83 % ± 0 (83–83) | 85 % ± 0 (85–85) |
| System B (one agent) | not run yet | | | | |
| System C (multi-agent) | not run yet | | | | |

**French CVs**

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 62 % ± 0 (62–62) | 65 % ± 0 (65–65) |
| System B (one agent) | not run yet | | | | |
| System C (multi-agent) | not run yet | | | | |

Arabic CVs: none to score (D-030, Arabic is interface-only). System B has no profile job of its own: in the app it uses System C's profile (D-037, D-038).

## Matching (the "Find internships" job)

Each profile's 3 or 4 labeled postings, ranked from the same rules profile by every system (D-038).

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 94 % ± 0 (94–94) | 88 % ± 0 (88–88) | 100 % ± 0 (100–100) |
| System B (one agent) | not run yet | | |
| System C (multi-agent) | not run yet | | |

**English CVs**

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 100 % ± 0 (100–100) | 91 % ± 0 (91–91) | 100 % ± 0 (100–100) |
| System B (one agent) | not run yet | | |
| System C (multi-agent) | not run yet | | |

**French CVs**

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 83 % ± 0 (83–83) | 83 % ± 0 (83–83) | 100 % ± 0 (100–100) |
| System B (one agent) | not run yet | | |
| System C (multi-agent) | not run yet | | |

Arabic CVs: none to score (D-030, Arabic is interface-only).

## Completion, failures, time and cost

| System | Completion rate | Failure rate | Seconds a profile | LLM calls a profile | Tokens a profile |
|---|---|---|---|---|---|
| System A (rules) | 100 % ± 0 (100–100) | – | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) |
| System B (one agent) | not run yet | | | | |
| System C (multi-agent) | not run yet | | | | |

Completion rate: jobs that ended with a result. Failure rate: agent steps that failed after their retries (the rules then fill in). Money: $0 for every run (free models, D-034).

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| System | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| System A (rules) | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) |
| System B (one agent) | not run yet | | | |
| System C (multi-agent) | not run yet | | | |
