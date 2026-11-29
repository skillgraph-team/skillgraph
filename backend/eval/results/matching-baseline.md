# Matching results: baseline

Written by `python -m eval.match --system baseline` over 57 labeled pairs (`eval/data/opportunities/relevance.json`).

| Counted as relevant | Precision | Recall | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|
| strong | 100 % | 39 % | 67 % | 12 | 0 | 19 | 26 |
| strong or partial | 82 % | 100 % | 88 % | 31 | 7 | 0 | 19 |

## Every pair

| Profile | Posting | Label | Category | Score | Required not matched | Label's reason |
|---|---|---|---|---|---|---|
| p01 | o01 | relevant | strong | 0.74 | – | Python API project with FastAPI and PostgreSQL in owned repos; third-year student fits the level. |
| p01 | o31 | relevant | partial | 0.72 | django | Required Python web API, SQL and Git are all shown; Django isn't required (FastAPI accepted). |
| p01 | o11 | not relevant | weak | 0.20 | ios, swift, swiftui | Requires Swift, SwiftUI and an iOS app; the profile has none. |
| p01 | o05 | not relevant | weak | 0.15 | deep-learning, pytorch, artificial-intelligence, machine-learning, computer-vision | Requires PyTorch and deep learning for images at master's level; the profile has neither. |
| p02 | o02 | relevant | partial | 0.70 | communication, statistics | Internship with pandas and SQL reports and Power BI dashboards matches every requirement. |
| p02 | o25 | relevant | partial | 0.80 | statistics | Churn modeling with scikit-learn and XGBoost, pandas and SQL: a direct match. |
| p02 | o05 | not relevant | partial | 0.46 | deep-learning, pytorch, computer-vision | Requires PyTorch and deep learning for images; the profile only has classical machine learning. |
| p02 | o06 | not relevant | weak | 0.15 | ci-cd, docker, bash, linux, cloud-computing | DevOps role (Docker, CI/CD, Linux); the profile has none of these. |
| p03 | o03 | relevant | strong | 0.77 | – | React and TypeScript shown in several owned repos, plus HTML/CSS and Jest; bootcamp graduates welcome. |
| p03 | o26 | relevant | strong | 0.79 | – | Same stack as the profile (React, TypeScript, Figma, Jest), junior level, bootcamp graduates welcome. |
| p03 | o13 | not relevant | partial | 0.51 | express, mongodb, vue, databases | Requires a back end the candidate wrote in Node.js/Express; the profile's back end was written by a classmate. |
| p03 | o04 | not relevant | weak | 0.16 | java, spring-boot, sql, databases | Requires Java, Spring Boot and a year of experience; the profile has none. |
| p04 | o33 | relevant | partial | 0.46 | – | Second-year summer internship asking only for Java or Python basics, which the profile claims. |
| p04 | o01 | not relevant | weak | 0.07 | sql, databases, api-design, git | Requires an API project, SQL and Git and a third-year level; the profile has only claimed languages. |
| p04 | o04 | not relevant | weak | 0.14 | spring-boot, sql, databases | Requires a degree and a year of Java/Spring Boot experience; the profile is a second-year student. |
| p05 | o04 | relevant | strong | 0.90 | – | A year of Java/Spring Boot, PostgreSQL and JUnit work matches every requirement. |
| p05 | o24 | relevant | strong | 0.78 | – | Java, Spring Boot, JUnit and SQL from professional experience match all requirements. |
| p05 | o33 | not relevant | partial | 0.56 | python | Aimed at second-year students; the profile is a graduate with a year of experience, so the level doesn't fit. |
| p05 | o07 | not relevant | weak | 0.26 | flutter, dart | Requires Flutter and Dart; the profile has none. |
| p06 | o05 | relevant | strong | 0.71 | – | U-Net segmentation of MRI scans in PyTorch is exactly the internship's topic. |
| p06 | o18 | relevant | partial | 0.67 | – | Fine-tuned BERT with Hugging Face Transformers and PyTorch, as required. |
| p06 | o02 | not relevant | weak | 0.20 | pandas, sql, power-bi, statistics, business-intelligence, communication | Requires SQL and Power BI; the profile has neither. |
| p07 | o06 | relevant | strong | 0.87 | – | Docker, GitHub Actions, Terraform, Linux and Bash are shown in projects and an owned repo. |
| p07 | o17 | relevant | strong | 0.92 | – | AWS certificate, Terraform repo, GitHub Actions and Linux scripting match every requirement. |
| p07 | o27 | relevant | strong | 0.76 | – | Linux, Docker, a CI/CD tool and Bash/Python scripting are all present. |
| p07 | o09 | not relevant | weak | 0.20 | c, embedded-systems, communication | Requires C on microcontrollers and communication buses; the profile has none. |
| p08 | o07 | relevant | partial | 0.67 | rest-api | Flutter/Dart app with Firebase in an owned repo matches the required stack. |
| p08 | o11 | not relevant | weak | 0.24 | ios, swiftui, swift | Requires Swift and SwiftUI; the profile builds iOS apps with Flutter, not Swift. |
| p08 | o15 | not relevant | weak | 0.27 | c#, unity | Requires C# and Unity; the profile has neither. |
| p09 | o08 | relevant | partial | 0.69 | – | Networking, Linux, Python scripting and CTF experience, as required; Splunk is only a plus. |
| p09 | o28 | relevant | partial | 0.68 | – | CTF work, Burp Suite, Nmap, Linux and Python match the pentest requirements. |
| p09 | o03 | not relevant | weak | 0.00 | react, typescript, html, css, responsive-design, git | Requires React and TypeScript; the profile has neither. |
| p10 | o09 | relevant | partial | 0.76 | communication | STM32 firmware in C with I2C and UART, and FreeRTOS: a direct match. |
| p10 | o32 | relevant | partial | 0.70 | communication | C on STM32 with sensor buses, FreeRTOS listed: matches all requirements. |
| p10 | o14 | not relevant | partial | 0.40 | unreal-engine | Requires strong C++ beyond coursework and Unreal Engine; the profile's C++ is an Arduino project, no Unreal. |
| p11 | o10 | relevant | partial | 0.74 | playwright | Cypress and pytest API tests from an internship, plus a Cypress repo, match every requirement. |
| p11 | o30 | relevant | strong | 0.82 | – | Test automation experience with Cypress, Python and JavaScript, Postman and Jira. |
| p11 | o01 | not relevant | partial | 0.43 | git | Requires building APIs in Python; the profile tests APIs but has never built one. |
| p12 | o20 | relevant | strong | 0.78 | – | PHP and Laravel internship and repo, HTML/CSS and MySQL: matches every requirement. |
| p12 | o19 | relevant | partial | 0.65 | symfony | PHP with an MVC framework (Laravel accepted), MySQL and Git, as required. |
| p12 | o21 | not relevant | weak | 0.08 | apache-spark, big-data, data-engineering, python | Requires Python, SQL and Spark at master's level; the profile has none of Python or Spark. |
| p13 | o21 | relevant | partial | 0.62 | – | Airflow and Spark pipelines in a data internship, Python and SQL: a direct match. |
| p13 | o12 | relevant | partial | 0.51 | etl | Six months of Spark and Airflow pipeline work counts as the required experience; Python, SQL, Spark all shown. |
| p13 | o25 | not relevant | weak | 0.36 | data-science, scikit-learn, machine-learning, statistics | Requires machine learning with scikit-learn; the profile has none. |
| p14 | o16 | relevant | partial | 0.49 | it-support | Work-study in IT support with Windows, Active Directory, Cisco switches and VLANs matches every requirement. |
| p14 | o23 | relevant | partial | 0.60 | – | BTS SIO SISR with Windows, Active Directory, Cisco, VLAN and GLPI experience: a direct match. |
| p14 | o08 | not relevant | partial | 0.43 | cybersecurity | Requires Python scripting and security monitoring; the profile only has 'notions de Python' and no security work. |
| p14 | o06 | not relevant | weak | 0.16 | ci-cd, docker, bash, cloud-computing | Requires Docker and CI/CD; the profile has neither. |
| p15 | o22 | relevant | partial | 0.72 | postgresql | Node.js/Express API and Vue.js front end in owned repos, MongoDB, Docker and GitLab CI: matches all. |
| p15 | o13 | relevant | partial | 0.76 | react | Node.js, Express, MongoDB and Vue.js, shown in owned repos, match every requirement. |
| p15 | o03 | not relevant | weak | 0.27 | react, html, responsive-design, css | Requires React; the profile works with Vue.js, not React. |
| p16 | o15 | relevant | strong | 0.72 | – | Unity and C# game jam project in an owned repo matches every requirement. |
| p16 | o14 | not relevant | weak | 0.34 | unreal-engine | Requires strong C++ and Unreal Engine experience; the profile has C++ from a course and only wants to learn Unreal. |
| p16 | o29 | not relevant | weak | 0.18 | asp.net, sql-server | Requires ASP.NET Core web development; the profile's C# is Unity game code only. |
| p17 | o24 | relevant | partial | 0.66 | – | Java, Spring Boot, JUnit and Mockito from an internship, plus SQL: matches every requirement. |
| p17 | o04 | not relevant | partial | 0.68 | – | The stack matches, but the posting asks for at least a year of Java/Spring Boot and the profile has a six-month internship. |
| p17 | o31 | not relevant | weak | 0.31 | python, django, flask, fastapi | Requires a Python web API project; the profile has no Python. |
