# Failure recovery: the multi-agent system with injected failures

Written by `python -m eval.recovery`. A share of the LLM calls fail on purpose (eval/faults.py): half as an unavailable model (the step is retried, 3 attempts), half as an answer that isn't JSON (one repair, then a retry). Rate 0 is the same system's M9.2 runs on the same profiles. Each cell is the mean over the row's runs.

| System | Injected failure rate | Runs | Calls failed | Completion rate | Failure rate (agent steps) | Skills F1 | Precision@1 | Seconds a profile | LLM calls a profile |
|---|---|---|---|---|---|---|---|---|---|
| System C (multi-agent) | 0 % | 3 | 0 % | 100 % | 3 % | 94 % | 89 % | 210 | 29 |
| System C (multi-agent) | 10 % | 1 | 11 % | 100 % | 4 % | 93 % | 100 % | 112 | 40 |
| System C (multi-agent) | 30 % | 1 | 33 % | 92 % | 12 % | 90 % | 100 % | 38 | 42 |

Profiles: p01, p03, p05, p12, p14, p16. Completion rate: jobs that ended with a result. Failure rate: agent steps that still failed after their retries; the rules then filled in, so a job can complete with failed steps. Skills F1 is System C's profile job.
