# Final results: rules, one agent, several agents

Written by `python -m eval.summary` from every full run in `eval/results/runs/` (`python -m eval.run --system <system> --run N`). Each cell: **mean ± standard deviation (lowest–highest)** over the runs. How each number is computed: `eval/scoring.py`, `eval/jobs.py`; what the systems get: D-038.

| System | Runs | Dates | Models |
|---|---|---|---|
| System A (rules) | 3 | 2026-12-02 | rules (no LLM) |
| System B (one agent) | 3 | 2026-12-05 | gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b) |
| System C (multi-agent) | 3 | 2026-12-02, 2026-12-04, 2026-12-05 | gemini,ollama (gemini-3.5-flash-lite, qwen2.5:7b) |

## Skills found (the profile job)

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 95 % ± 0 (95–95) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 76 % ± 0 (76–76) | 79 % ± 0 (79–79) |
| System B (one agent) | not applicable (see below) | | | | |
| System C (multi-agent) | 91 % ± 0 (91–91) | 97 % ± 1 (96–98) | 94 % ± 0 (94–94) | 89 % ± 1 (87–89) | 88 % ± 0 (87–88) |

**English CVs**

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 95 % ± 0 (95–95) | 96 % ± 0 (96–96) | 95 % ± 0 (95–95) | 83 % ± 0 (83–83) | 85 % ± 0 (85–85) |
| System B (one agent) | not applicable (see below) | | | | |
| System C (multi-agent) | 91 % ± 1 (90–92) | 98 % ± 1 (96–99) | 94 % ± 0 (94–95) | 87 % ± 2 (85–88) | 86 % ± 1 (85–87) |

**French CVs**

| System | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|
| System A (rules) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 96 % ± 0 (96–96) | 62 % ± 0 (62–62) | 65 % ± 0 (65–65) |
| System B (one agent) | not applicable (see below) | | | | |
| System C (multi-agent) | 91 % ± 2 (90–94) | 97 % ± 1 (96–99) | 94 % ± 1 (93–95) | 92 % ± 0 (92–92) | 90 % ± 2 (88–91) |

Arabic CVs: none to score (D-030, Arabic is interface-only). System B has no profile job of its own: in the app it uses System C's profile (D-037, D-038).

## Matching (the "Find internships" job)

Each profile's 3 or 4 labeled postings, ranked from the same rules profile by every system (D-038).

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 94 % ± 0 (94–94) | 88 % ± 0 (88–88) | 100 % ± 0 (100–100) |
| System B (one agent) | 100 % ± 0 (100–100) | 88 % ± 0 (88–88) | 98 % ± 4 (94–100) |
| System C (multi-agent) | 96 % ± 3 (94–100) | 84 % ± 2 (82–85) | 94 % ± 5 (90–100) |

**English CVs**

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 100 % ± 0 (100–100) | 91 % ± 0 (91–91) | 100 % ± 0 (100–100) |
| System B (one agent) | 100 % ± 0 (100–100) | 91 % ± 0 (91–91) | 100 % ± 0 (100–100) |
| System C (multi-agent) | 100 % ± 0 (100–100) | 88 % ± 3 (86–91) | 95 % ± 4 (92–100) |

**French CVs**

| System | Precision@1 | Precision@2 | Strong precision |
|---|---|---|---|
| System A (rules) | 83 % ± 0 (83–83) | 83 % ± 0 (83–83) | 100 % ± 0 (100–100) |
| System B (one agent) | 100 % ± 0 (100–100) | 83 % ± 0 (83–83) | 95 % ± 8 (86–100) |
| System C (multi-agent) | 89 % ± 10 (83–100) | 78 % ± 5 (75–83) | 92 % ± 7 (86–100) |

Arabic CVs: none to score (D-030, Arabic is interface-only).

## Completion, failures, time and cost

| System | Completion rate | Failure rate | Seconds a profile | LLM calls a profile | Tokens a profile |
|---|---|---|---|---|---|
| System A (rules) | 100 % ± 0 (100–100) | – | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) |
| System B (one agent) | 100 % ± 0 (100–100) | 0 % ± 0 (0–0) | 32 ± 11 (26–44) | 4 ± 0 (4–5) | 66,593 ± 6,196 (61,423–73,462) |
| System C (multi-agent) | 100 % ± 0 (100–100) | 5 % ± 1 (3–6) | 247 ± 40 (208–287) | 31 ± 2 (29–33) | 80,978 ± 4,682 (76,303–85,667) |

Completion rate: jobs that ended with a result. Failure rate: agent steps that failed after their retries (the rules then fill in). Money: $0 for every run (free models, D-034).

Jobs that failed or stopped: none.

## Coordination overhead (matching job, per matched posting)

| System | Agent steps | LLM calls | Tokens | Seconds |
|---|---|---|---|---|
| System A (rules) | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) | 0 ± 0 (0–0) |
| System B (one agent) | 1 ± 0 (1–1) | 2 ± 0 (1–2) | 22,198 ± 2,065 (20,474–24,487) | 11 ± 4 (9–15) |
| System C (multi-agent) | 3 ± 0 (3–3) | 4 ± 0 (4–4) | 13,745 ± 738 (12,919–14,342) | 38 ± 5 (34–44) |
| **C minus B** (means) | +2.0 | +2.5 | -8,452.9 | +26.8 |
