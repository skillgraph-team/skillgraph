# Results: agents

Written by `python -m eval.run --system agents` over 17 profiles. How scores are computed: `eval/scoring.py`.

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 92 % | 68 % | 78 % | 88 % | 85 % |
| CVs in en | 162 | 91 % | 54 % | 67 % | 84 % | 84 % |
| CVs in fr | 81 | 94 % | 96 % | 95 % | 92 % | 87 % |

## Cost and time

- Money: $0.00. Time: 2853.9 s in total, 167.9 s per profile.
- LLM: 322 calls, 656278 tokens in, 56902 tokens out. Providers: qwen2.5:7b.
- Runs that failed or stopped: p01, p05, p07, p09.

## Per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 0 % | 0 % | 0 % | – | – |
| p02 | 17 | 100 % | 100 % | 100 % | 76 % | 76 % |
| p03 | 17 | 89 % | 100 % | 94 % | 76 % | 76 % |
| p04 | 14 | 100 % | 86 % | 92 % | 100 % | 100 % |
| p05 | 19 | 0 % | 0 % | 0 % | – | – |
| p06 | 15 | 88 % | 100 % | 94 % | 73 % | 80 % |
| p07 | 18 | 0 % | 0 % | 0 % | – | – |
| p08 | 9 | 82 % | 100 % | 90 % | 100 % | 100 % |
| p09 | 13 | 0 % | 0 % | 0 % | – | – |
| p10 | 6 | 100 % | 83 % | 91 % | 100 % | 100 % |
| p11 | 12 | 80 % | 100 % | 89 % | 83 % | 75 % |
| p12 | 13 | 87 % | 100 % | 93 % | 77 % | 77 % |
| p13 | 16 | 94 % | 94 % | 94 % | 93 % | 93 % |
| p14 | 7 | 100 % | 71 % | 83 % | 100 % | 80 % |
| p15 | 19 | 100 % | 100 % | 100 % | 95 % | 84 % |
| p16 | 9 | 82 % | 100 % | 90 % | 100 % | 100 % |
| p17 | 17 | 100 % | 100 % | 100 % | 94 % | 88 % |

## What it got wrong

- **p01**: missed: backend-development, c, databases, debugging, docker, english, fastapi, flask, git, linux, networking, operating-systems, postgresql, programming, pytest, python, rest-api, software-engineering, spanish, sql, sqlalchemy, sqlite
- **p02**: wrong status: data-analysis: unverified → demonstrated, excel: unverified → claimed, matplotlib: unverified → claimed, numpy: unverified → claimed
- **p03**: wrong: api-design, testing; wrong status: accessibility: unverified → claimed, html: unverified → claimed, node.js: demonstrated → claimed, web-development: claimed → unverified
- **p04**: missed: kotlin, mobile-development
- **p05**: missed: agile, backend-development, code-review, containerization, databases, docker, git, gitlab, java, junit, kafka, kubernetes, postgresql, rest-api, scrum, software-engineering, spring-boot, sql, unit-testing
- **p06**: wrong: dotnet, machine-learning; wrong status: artificial-intelligence: claimed → unverified, docker: unverified → claimed, hugging-face: claimed → demonstrated, python: demonstrated → claimed
- **p07**: missed: aws, bash, ci-cd, cloud-computing, devops, docker, ec2, github-actions, it-support, kubernetes, linux, monitoring, networking, nginx, python, s3, tcp-ip, terraform
- **p08**: wrong: cloud-computing, identity-access-management
- **p09**: missed: bash, cryptography, cybersecurity, it-support, linux, networking, penetration-testing, python, rust, siem, tcp-ip, windows-administration, wireshark
- **p10**: missed: embedded-systems
- **p11**: wrong: api-design, rest-api, unit-testing; wrong status: test-automation: unverified → demonstrated, testing: claimed → demonstrated
- **p12**: wrong: identity-access-management, unit-testing; wrong status: english: unverified → claimed, javascript: unverified → claimed, web-development: unverified → demonstrated
- **p13**: missed: data-visualization; wrong: tableau; wrong status: data-engineering: unverified → demonstrated
- **p14**: missed: it-support, networking
- **p15**: wrong status: software-engineering: claimed → unverified
- **p16**: wrong: c, ui-ux-design
- **p17**: wrong status: hibernate: claimed → demonstrated
