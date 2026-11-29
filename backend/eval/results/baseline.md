# Results: baseline

Written by `python -m eval.run --system baseline` over 17 profiles. How scores are computed: `eval/scoring.py`.

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| **All** | 243 | 95 % | 96 % | 96 % | 76 % | 79 % |
| CVs in en | 162 | 95 % | 96 % | 95 % | 83 % | 85 % |
| CVs in fr | 81 | 96 % | 96 % | 96 % | 62 % | 65 % |

## Cost and time

- Money: $0.00. Time: 0.03 s in total, 0.0 s per profile.

## Per profile

| | Labeled skills | Precision | Recall | F1 | Status accuracy | Confidence accuracy |
|---|---|---|---|---|---|---|
| p01 | 22 | 91 % | 95 % | 93 % | 95 % | 95 % |
| p02 | 17 | 100 % | 100 % | 100 % | 82 % | 76 % |
| p03 | 17 | 89 % | 100 % | 94 % | 71 % | 71 % |
| p04 | 14 | 100 % | 86 % | 92 % | 100 % | 100 % |
| p05 | 19 | 100 % | 95 % | 97 % | 78 % | 78 % |
| p06 | 15 | 94 % | 100 % | 97 % | 80 % | 93 % |
| p07 | 18 | 100 % | 89 % | 94 % | 81 % | 88 % |
| p08 | 9 | 82 % | 100 % | 90 % | 89 % | 89 % |
| p09 | 13 | 100 % | 100 % | 100 % | 69 % | 85 % |
| p10 | 6 | 100 % | 83 % | 91 % | 100 % | 100 % |
| p11 | 12 | 92 % | 100 % | 96 % | 75 % | 75 % |
| p12 | 13 | 93 % | 100 % | 96 % | 69 % | 69 % |
| p13 | 16 | 94 % | 94 % | 94 % | 47 % | 53 % |
| p14 | 7 | 100 % | 71 % | 83 % | 60 % | 80 % |
| p15 | 19 | 100 % | 100 % | 100 % | 53 % | 53 % |
| p16 | 9 | 90 % | 100 % | 95 % | 78 % | 78 % |
| p17 | 17 | 100 % | 100 % | 100 % | 71 % | 76 % |

## What it got wrong

- **p01**: missed: debugging; wrong: api-design, identity-access-management; wrong status: programming: claimed → demonstrated
- **p02**: wrong status: data-analysis: unverified → demonstrated, power-bi: claimed → demonstrated, xgboost: claimed → demonstrated
- **p03**: wrong: api-design, testing; wrong status: backend-development: demonstrated → claimed, jest: claimed → demonstrated, node.js: demonstrated → claimed, unit-testing: claimed → demonstrated, web-development: claimed → unverified
- **p04**: missed: kotlin, mobile-development
- **p05**: missed: containerization; wrong status: code-review: claimed → demonstrated, docker: claimed → demonstrated, gitlab: claimed → demonstrated, software-engineering: unverified → claimed
- **p06**: wrong: dotnet; wrong status: artificial-intelligence: claimed → unverified, hugging-face: claimed → demonstrated, pytorch: claimed → demonstrated
- **p07**: missed: ci-cd, monitoring; wrong status: aws: claimed → demonstrated, docker: claimed → demonstrated, it-support: claimed → demonstrated
- **p08**: wrong: cloud-computing, identity-access-management; wrong status: mobile-development: claimed → unverified
- **p09**: wrong status: cryptography: claimed → demonstrated, cybersecurity: claimed → unverified, it-support: claimed → demonstrated, tcp-ip: claimed → demonstrated
- **p10**: missed: embedded-systems
- **p11**: wrong: api-design; wrong status: jira: claimed → demonstrated, test-automation: unverified → demonstrated, testing: claimed → demonstrated
- **p12**: wrong: identity-access-management; wrong status: css: claimed → demonstrated, html: claimed → demonstrated, mysql: claimed → demonstrated, web-development: unverified → demonstrated
- **p13**: missed: data-visualization; wrong: tableau; wrong status: apache-spark: claimed → demonstrated, big-data: claimed → unverified, data-engineering: claimed → demonstrated, data-warehousing: claimed → demonstrated, pandas: claimed → demonstrated, postgresql: claimed → demonstrated, power-bi: claimed → demonstrated, sql: claimed → demonstrated
- **p14**: missed: it-support, networking; wrong status: cisco: claimed → demonstrated, windows-administration: claimed → demonstrated
- **p15**: wrong status: docker: claimed → demonstrated, express: claimed → demonstrated, frontend-development: claimed → demonstrated, full-stack-development: claimed → demonstrated, mongodb: claimed → demonstrated, rest-api: claimed → demonstrated, software-engineering: claimed → unverified, unit-testing: claimed → demonstrated, websockets: claimed → demonstrated
- **p16**: wrong: ui-ux-design; wrong status: programming: claimed → demonstrated, unity: claimed → demonstrated
- **p17**: wrong status: backend-development: claimed → demonstrated, java: claimed → demonstrated, junit: claimed → demonstrated, scrum: claimed → demonstrated, unit-testing: claimed → demonstrated
