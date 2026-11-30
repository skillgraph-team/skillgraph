# Matching results: agents

Written by `python -m eval.match --system agents` over 57 labeled pairs (`eval/data/opportunities/relevance.json`).

| Counted as relevant | Precision | Recall | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|
| strong | 100 % | 35 % | 65 % | 11 | 0 | 20 | 26 |
| strong or partial | 72 % | 100 % | 79 % | 31 | 12 | 0 | 14 |

**Cost:** qwen2.5:7b, $0.00, 90 LLM calls, 301070 tokens in / 32857 out, 1671.3 s (29.3 s a pair). 7 skills re-checked by the Evidence Agent, 12 corrections of the agent's answers. Explained by the rules after a failure: p06×o05, p09×o08, p09×o28, p12×o20, p14×o23. No result (run stopped): –.

## Every pair

| Profile | Posting | Label | Category | Rules | Score | Required not matched | Label's reason |
|---|---|---|---|---|---|---|---|
| p01 | o01 | relevant | strong | strong | 0.74 | – | Python API project with FastAPI and PostgreSQL in owned repos; third-year student fits the level. |
| p01 | o31 | relevant | partial | partial | 0.72 | django | Required Python web API, SQL and Git are all shown; Django isn't required (FastAPI accepted). |
| p01 | o11 | not relevant | weak | weak | 0.20 | ios, swift, swiftui | Requires Swift, SwiftUI and an iOS app; the profile has none. |
| p01 | o05 | not relevant | weak | weak | 0.15 | deep-learning, pytorch, artificial-intelligence, machine-learning, computer-vision | Requires PyTorch and deep learning for images at master's level; the profile has neither. |
| p02 | o02 | relevant | partial | partial | 0.70 | statistics, communication | Internship with pandas and SQL reports and Power BI dashboards matches every requirement. |
| p02 | o25 | relevant | partial | partial | 0.80 | statistics | Churn modeling with scikit-learn and XGBoost, pandas and SQL: a direct match. |
| p02 | o05 | not relevant | partial | partial | 0.46 | deep-learning, pytorch, computer-vision | Requires PyTorch and deep learning for images; the profile only has classical machine learning. |
| p02 | o06 | not relevant | weak | weak | 0.15 | ci-cd, docker, bash, cloud-computing, linux | DevOps role (Docker, CI/CD, Linux); the profile has none of these. |
| p03 | o03 | relevant | strong | strong | 0.77 | – | React and TypeScript shown in several owned repos, plus HTML/CSS and Jest; bootcamp graduates welcome. |
| p03 | o26 | relevant | strong | strong | 0.79 | – | Same stack as the profile (React, TypeScript, Figma, Jest), junior level, bootcamp graduates welcome. |
| p03 | o13 | not relevant | partial | partial | 0.51 | express, mongodb, vue, databases | Requires a back end the candidate wrote in Node.js/Express; the profile's back end was written by a classmate. |
| p03 | o04 | not relevant | weak | weak | 0.16 | java, spring-boot, sql, databases | Requires Java, Spring Boot and a year of experience; the profile has none. |
| p04 | o33 | relevant | partial | partial | 0.46 | – | Second-year summer internship asking only for Java or Python basics, which the profile claims. |
| p04 | o01 | not relevant | weak | weak | 0.07 | sql, databases, api-design, git | Requires an API project, SQL and Git and a third-year level; the profile has only claimed languages. |
| p04 | o04 | not relevant | partial | weak | 0.14 | spring-boot, sql, databases | Requires a degree and a year of Java/Spring Boot experience; the profile is a second-year student. |
| p05 | o04 | relevant | strong | strong | 0.90 | – | A year of Java/Spring Boot, PostgreSQL and JUnit work matches every requirement. |
| p05 | o24 | relevant | partial | strong | 0.78 | – | Java, Spring Boot, JUnit and SQL from professional experience match all requirements. |
| p05 | o33 | not relevant | partial | partial | 0.56 | python | Aimed at second-year students; the profile is a graduate with a year of experience, so the level doesn't fit. |
| p05 | o07 | not relevant | partial | weak | 0.26 | flutter, dart | Requires Flutter and Dart; the profile has none. |
| p06 | o05 | relevant | strong | strong | 0.71 | – | U-Net segmentation of MRI scans in PyTorch is exactly the internship's topic. |
| p06 | o18 | relevant | partial | partial | 0.67 | – | Fine-tuned BERT with Hugging Face Transformers and PyTorch, as required. |
| p06 | o02 | not relevant | partial | weak | 0.20 | pandas, sql, power-bi, statistics, business-intelligence, communication | Requires SQL and Power BI; the profile has neither. |
| p07 | o06 | relevant | partial | strong | 0.87 | python | Docker, GitHub Actions, Terraform, Linux and Bash are shown in projects and an owned repo. |
| p07 | o17 | relevant | partial | strong | 0.92 | python | AWS certificate, Terraform repo, GitHub Actions and Linux scripting match every requirement. |
| p07 | o27 | relevant | strong | strong | 0.76 | – | Linux, Docker, a CI/CD tool and Bash/Python scripting are all present. |
| p07 | o09 | not relevant | weak | weak | 0.20 | c, embedded-systems, communication | Requires C on microcontrollers and communication buses; the profile has none. |
| p08 | o07 | relevant | partial | partial | 0.67 | rest-api | Flutter/Dart app with Firebase in an owned repo matches the required stack. |
| p08 | o11 | not relevant | weak | weak | 0.24 | ios, swift, swiftui | Requires Swift and SwiftUI; the profile builds iOS apps with Flutter, not Swift. |
| p08 | o15 | not relevant | weak | weak | 0.27 | c#, unity | Requires C# and Unity; the profile has neither. |
| p09 | o08 | relevant | partial | partial | 0.69 | – | Networking, Linux, Python scripting and CTF experience, as required; Splunk is only a plus. |
| p09 | o28 | relevant | partial | partial | 0.68 | – | CTF work, Burp Suite, Nmap, Linux and Python match the pentest requirements. |
| p09 | o03 | not relevant | weak | weak | 0.00 | react, typescript, html, css, responsive-design, git | Requires React and TypeScript; the profile has neither. |
| p10 | o09 | relevant | partial | partial | 0.76 | communication | STM32 firmware in C with I2C and UART, and FreeRTOS: a direct match. |
| p10 | o32 | relevant | partial | partial | 0.70 | communication | C on STM32 with sensor buses, FreeRTOS listed: matches all requirements. |
| p10 | o14 | not relevant | weak | partial | 0.40 | unreal-engine | Requires strong C++ beyond coursework and Unreal Engine; the profile's C++ is an Arduino project, no Unreal. |
| p11 | o10 | relevant | partial | partial | 0.74 | playwright | Cypress and pytest API tests from an internship, plus a Cypress repo, match every requirement. |
| p11 | o30 | relevant | strong | strong | 0.82 | – | Test automation experience with Cypress, Python and JavaScript, Postman and Jira. |
| p11 | o01 | not relevant | partial | partial | 0.43 | git | Requires building APIs in Python; the profile tests APIs but has never built one. |
| p12 | o20 | relevant | strong | strong | 0.78 | – | PHP and Laravel internship and repo, HTML/CSS and MySQL: matches every requirement. |
| p12 | o19 | relevant | partial | partial | 0.65 | symfony | PHP with an MVC framework (Laravel accepted), MySQL and Git, as required. |
| p12 | o21 | not relevant | weak | weak | 0.08 | apache-spark, big-data, data-engineering, python | Requires Python, SQL and Spark at master's level; the profile has none of Python or Spark. |
| p13 | o21 | relevant | strong | partial | 0.62 | – | Airflow and Spark pipelines in a data internship, Python and SQL: a direct match. |
| p13 | o12 | relevant | partial | partial | 0.51 | etl | Six months of Spark and Airflow pipeline work counts as the required experience; Python, SQL, Spark all shown. |
| p13 | o25 | not relevant | partial | weak | 0.36 | data-science, scikit-learn, statistics, machine-learning | Requires machine learning with scikit-learn; the profile has none. |
| p14 | o16 | relevant | partial | partial | 0.49 | it-support | Work-study in IT support with Windows, Active Directory, Cisco switches and VLANs matches every requirement. |
| p14 | o23 | relevant | partial | partial | 0.60 | – | BTS SIO SISR with Windows, Active Directory, Cisco, VLAN and GLPI experience: a direct match. |
| p14 | o08 | not relevant | partial | partial | 0.43 | cybersecurity | Requires Python scripting and security monitoring; the profile only has 'notions de Python' and no security work. |
| p14 | o06 | not relevant | weak | weak | 0.16 | ci-cd, docker, bash, cloud-computing | Requires Docker and CI/CD; the profile has neither. |
| p15 | o22 | relevant | partial | partial | 0.72 | postgresql | Node.js/Express API and Vue.js front end in owned repos, MongoDB, Docker and GitLab CI: matches all. |
| p15 | o13 | relevant | partial | partial | 0.76 | react | Node.js, Express, MongoDB and Vue.js, shown in owned repos, match every requirement. |
| p15 | o03 | not relevant | weak | weak | 0.27 | react, html, css, responsive-design | Requires React; the profile works with Vue.js, not React. |
| p16 | o15 | relevant | strong | strong | 0.72 | – | Unity and C# game jam project in an owned repo matches every requirement. |
| p16 | o14 | not relevant | partial | weak | 0.34 | unreal-engine | Requires strong C++ and Unreal Engine experience; the profile has C++ from a course and only wants to learn Unreal. |
| p16 | o29 | not relevant | weak | weak | 0.18 | asp.net, sql-server | Requires ASP.NET Core web development; the profile's C# is Unity game code only. |
| p17 | o24 | relevant | strong | partial | 0.66 | – | Java, Spring Boot, JUnit and Mockito from an internship, plus SQL: matches every requirement. |
| p17 | o04 | not relevant | partial | partial | 0.68 | sql | The stack matches, but the posting asks for at least a year of Java/Spring Boot and the profile has a six-month internship. |
| p17 | o31 | not relevant | partial | weak | 0.31 | python, django, flask, fastapi | Requires a Python web API project; the profile has no Python. |

## Explanations

### p01 × o01 · strong

> **Your backend projects and skills match the internship requirements.**
> Matched: Backend development, REST APIs, Python, FastAPI, SQL, PostgreSQL, databases, and pytest. Git and Docker are listed in your CV. Missing: Code review and cloud computing. The posting is for third-year or master's students; you are in your third year. The main required skills are present, and the level fits.
> *Highlight your backend projects and skills in your application.*

### p01 × o31 · partial

> **You have most of the required skills, but are missing Django and test automation experience.**
> Matched: Backend development, REST APIs, Python, PostgreSQL, API design, Flask, FastAPI, SQL, Git, Docker. Django and test automation are required but missing. The posting asks for third-year or master's students, and you are a third-year student. Django is not demonstrated, and you have not written tests with pytest.
> *Highlight your FastAPI and Flask projects in your application and mention your interest in learning Django.*

### p01 × o11 · weak

> **You have some relevant experience but are missing key iOS development skills.**
> You have demonstrated unit testing with pytest, and listed Git as a tool. However, you are missing the required iOS development skills like Swift, SwiftUI, and experience with iOS apps. The posting asks for Combine and App Store publishing experience, which are not in your profile. The level fits as you are a third-year student, but the main required skills are missing.
> *Focus on iOS development projects and add them to your CV.*

### p01 × o05 · weak

> **You have Python experience but lack deep learning and AI knowledge.**
> Matched: Python, shown in your project and experience. Missing: Deep learning, artificial intelligence, machine learning, and computer vision. The posting asks for a master's student in AI, machine learning, or computer vision, which you are not. Level: The posting does not specify a level, so it is unknown whether you fit.
> *Consider taking online courses or projects in deep learning and AI to strengthen your profile.*

### p02 × o02 · partial

> **You have most of the required skills but need to strengthen your communication.**
> Matched: Python, pandas, SQL, Power BI, and data science. Business intelligence is also claimed. Statistics and scikit-learn are demonstrated. Level: you are a master's student, fitting the posting. Communication is missing. A plus is scikit-learn experience with retail or sales data, which you have.
> *Highlight your communication skills in your application and cover letter.*

### p02 × o25 · partial

> **You have most of the required skills, but need to strengthen your statistics background.**
> Matched: Data science, scikit-learn, pandas, SQL, Python, machine learning, and Power BI. To strengthen: statistics. Missing: Tableau. The posting asks for a master's student in data science or statistics, and you are a master's student. Your background in data science and machine learning is strong, but you need to show more in statistics.
> *Highlight your statistics coursework and projects in your application.*

### p02 × o05 · partial

> **You have the right background but lack deep learning experience.**
> Matched: Artificial intelligence and machine learning, shown in your experience and skills list. Python, demonstrated in your data cleaning project. Missing: Deep learning and computer vision, not mentioned in your profile. The posting asks for a master's student in AI, machine learning or computer vision, and you are a master's student in Data Science. The level fits, but you need to show deep learning experience.
> *Include a project or experience related to deep learning in your application.*

### p02 × o06 · weak

> **You have Python experience but lack key DevOps tools and cloud computing knowledge.**
> Matched: Python, demonstrated in your sales data project and skills list. Required skills like CI/CD, Docker, Kubernetes, and infrastructure as code are missing. Cloud computing is only hinted at. The posting asks for a student in computer science, networks, or cloud engineering, which you are not. The level is unknown as no specific experience is asked for.
> *Learn CI/CD tools and cloud computing basics to strengthen your profile.*

### p03 × o03 · strong

> **You have the required skills for this junior front-end role.**
> Matched: React, TypeScript, Figma, HTML, CSS, responsive design, Git, Tailwind CSS, accessibility. Level: your background and experience fit the posting's requirements. Nice-to-haves: unit testing, which you have claimed but with low confidence.
> *Highlight your projects and skills in your application.*

### p03 × o26 · strong

> **Your React and TypeScript projects match the posting’s requirements.**
> Matched: React, TypeScript, Figma, HTML, CSS, Git, accessibility, Tailwind CSS, shown in your projects and skills list. Level: you are a junior graduate, fitting the posting’s experience and qualifications. Unit testing, Jest, and testing are claimed but not strongly demonstrated.
> *Highlight your React and TypeScript projects in your application.*

### p03 × o13 · partial

> **You have most of the required skills, but are missing some backend technologies.**
> Matched: Node.js, React, TypeScript, and software engineering experience. Missing: REST APIs, Express, MongoDB, and databases. The posting asks for Node.js and Express, with a back end you wrote, and MongoDB or another database. You have experience with Node.js and React, and TypeScript, but not Express or MongoDB. The level fits as you are a graduate of a 6-month web development bootcamp.
> *Learn Express and work with MongoDB to strengthen your backend skills.*

### p03 × o04 · weak

> **Your background in front-end development and design is strong, but you lack the required Java and back-end skills.**
> Java and Spring Boot, required for the role, are missing. You have demonstrated backend development experience, but not with Java or Spring Boot. SQL and databases are also required, but not shown. The posting asks for a degree in computer science or software engineering, which you have. The level is unknown as you have no relevant experience. Nice-to-haves like Docker and Kafka are not in your profile.
> *Focus on learning Java and Spring Boot, and consider a project or internship that involves backend development.*

### p04 × o33 · partial

> **You have most of the required skills, but lack Git and code review experience.**
> Matched: Programming, Java, Python, HTML, and CSS. Level: You are a second-year student, which fits the posting. Missing: Git and code review, which are nice-to-have. SQL is also missing, but not required.
> *Learn Git and code review basics to strengthen your profile.*

### p04 × o01 · weak

> **You have Python, but lack key backend skills and experience.**
> Matched: Python, claimed in your skills list. Missing: API design, SQL, PostgreSQL, databases, code review, FastAPI, pytest, AWS, cloud computing, Docker. The posting asks for a third-year or master's student, and your background is in algorithms and data structures, object-oriented programming, and web basics. The level fits, but you need to strengthen your backend skills.
> *Consider projects or courses to gain experience in API design, SQL, and databases.*

### p04 × o04 · partial

> **You have the Java experience but lack backend and database skills.**
> Matched: Java and software engineering, shown in your education and skills list. Missing: backend development, REST APIs, Spring Boot, SQL, and databases. The posting asks for a degree and at least 1 year of Java experience, which you have. The level fits as you are a third-year student.
> *Focus on backend development and database skills, and consider a project or internship to gain experience.*

### p05 × o04 · strong

> **You have the required skills and a relevant background for this junior Java developer position.**
> Matched: Java, demonstrated in your experience and skills list. Backend development, REST APIs, Spring Boot, SQL, PostgreSQL, JUnit, and Docker, all shown in your projects and skills list. Scrum and software engineering, listed in your skills. Level: your background and experience fit the posting's requirements. Nice-to-haves: code review and Kafka, only hinted at.
> *Highlight your relevant projects and experiences in your application.*

### p05 × o24 · partial

> **You have most of the required skills, but need to strengthen Scrum and Docker.**
> Matched: REST APIs, Java, Spring Boot, unit testing, and SQL. Scrum and Docker are claimed but not demonstrated. The posting asks for a master's or engineering degree, which you will have by graduation. Your background shows one year of Java back-end experience, which fits the posting.
> *Highlight your Scrum and Docker experience in your application.*

### p05 × o33 · partial

> **You have the basics but lack Python and HTML/CSS.**
> Matched: Git, shown in your skills list. Programming and Java, demonstrated in your Java projects. SQL, shown in your PostgreSQL work. Level: you are a second-year student, fitting the posting. Missing: Python and HTML/CSS, which are nice-to-haves.
> *Highlight your Java experience and add a Python project to your profile.*

### p05 × o07 · partial

> **You have demonstrated REST APIs but are missing key Flutter and Dart skills.**
> Matched: REST APIs, shown in your project ('Developed REST endpoints in Java with Spring Boot for the shipment tracking service'). Flutter and Dart, required, are missing. Git, listed in your CV. The posting asks for Flutter and Dart, with at least one app you built, but you haven't shown any Flutter or Dart projects. The level is unknown as the posting doesn't specify a year of experience.
> *Create a Flutter or Dart project to strengthen your application.*

### p06 × o05 · strong

(no agent explanation: rules)

### p06 × o18 · partial

> **You have most of the required skills, but lack API design experience.**
> Matched: Hugging Face, shown in your project; PyTorch, demonstrated in your medical scans project; Artificial Intelligence, Natural Language Processing, and Machine Learning, claimed in your education; Python, shown in your project. Missing: API design, not mentioned. Level: you are a master's student, which fits the posting. Docker, a nice-to-have, is claimed.
> *Highlight your NLP and machine learning projects in your application.*

### p06 × o02 · partial

> **You have the data science background but lack some technical skills.**
> Matched: Python and data science, shown in your projects and skills list. Level: you are a master's student, fitting the posting. Missing: SQL, Power BI, and statistics. Business intelligence and clear communication are also required but not explicitly listed in your profile. Scikit-learn is a nice-to-have skill you have a hint of.
> *Focus on gaining SQL and Power BI experience, and consider brushing up on statistics.*

### p07 × o06 · partial

> **You have most of the required skills, but need to strengthen your Kubernetes and Python knowledge.**
> Matched: CI/CD, GitHub Actions, Docker, Infrastructure as Code, Terraform, Bash, Cloud Computing, and Linux. To strengthen: Kubernetes and Python. Level: you are a final-year student, which fits the posting. Nice-to-haves like cloud certifications are not required.
> *Focus on gaining more experience with Kubernetes and Python, and consider taking a course or working on a project to improve these skills.*

### p07 × o17 · partial

> **Your cloud projects and skills match the internship requirements.**
> Matched: Cloud computing, AWS, infrastructure-as-code, Terraform, Linux, Bash, and GitHub Actions, all demonstrated in your projects and skills list. Level: You are a final-year student, fitting the posting's requirements. Python, only claimed, could be strengthened.
> *Highlight your cloud projects in your application.*

### p07 × o27 · strong

> **Your background matches the posting's requirements.**
> Matched: CI/CD, demonstrated in your GitHub Actions project. Docker, Bash, Python, and AWS, claimed in your skills list and demonstrated in your projects. Kubernetes and Terraform, claimed and demonstrated. Cloud computing, shown in your experience. Level: your background fits the posting's requirements for a final-year student. GitLab CI is missing but not required.
> *Apply for the internship, highlighting your projects and skills.*

### p07 × o09 · weak

> **Missing key skills in embedded systems and C programming.**
> The posting requires C programming on microcontrollers and knowledge of embedded systems, which are missing from your profile. You have demonstrated programming skills but not specifically in C or embedded systems. Communication buses are also required but not shown. C++ and MATLAB are nice-to-have but not essential. The posting asks for a final-year engineering or master's student in embedded systems or electronics, which you are, but you lack the specific C and embedded systems experience.
> *Gain experience in C programming and embedded systems to better match the posting.*

### p08 × o07 · partial

> **You have most of the required skills, but lack experience with REST APIs.**
> Matched: Flutter, Dart, Firebase, and Git, shown in your projects and skills list. Android development, demonstrated in a course. Missing: Basic understanding of REST APIs, needed for connecting screens to the app’s backend. The posting doesn’t specify a level, so your background fits well.
> *Highlight your experience with Flutter and Firebase in your application.*

### p08 × o11 · weak

> **You have some relevant experience but lack key iOS development skills.**
> Matched: Mobile development, shown in your campus events app project. Git, listed in your skills. To strengthen: Swift and SwiftUI, with no evidence of iOS app development. Missing: Unit testing, accessibility, and iOS development. The posting asks for Combine and App Store experience, which you don't have. The level fits as you are a third-year student.
> *Focus on iOS development projects and gain experience with Swift and SwiftUI.*

### p08 × o15 · weak

> **Missing C# and Unity experience, but Git and UI/UX design are a good fit.**
> C# and Unity are required, but you have no evidence of experience with them. Git and UI/UX design are claimed in your profile and are nice-to-have. The posting doesn't specify a level, so your background fits. Consider adding a project or internship related to C# and Unity to strengthen your application.
> *Add a C# and Unity project to your profile.*

### p09 × o08 · partial

(no agent explanation: rules)

### p09 × o28 · partial

(no agent explanation: rules)

### p09 × o03 · weak

> **Your background in cybersecurity and Python doesn’t match the front-end skills required.**
> React, TypeScript, Figma, unit testing, HTML, CSS, responsive design, and Git are all missing from your profile. The posting asks for 0 to 2 years of experience, but your background is in cybersecurity and Python scripting. Tailwind CSS and accessibility are nice-to-have but not required.
> *Consider a front-end project or course to gain the necessary skills.*

### p10 × o09 · partial

> **You have most of the required skills but are missing communication buses experience.**
> Matched: C, embedded systems, and programming, shown in your projects and skills list. C++ and MATLAB are also demonstrated. Missing: communication buses (I2C, SPI, UART) are required but not shown. The posting asks for final-year engineering or master's students, which fits your background.
> *Highlight your experience with communication buses in your application.*

### p10 × o32 · partial

> **You have the core skills but lack some communication experience.**
> Matched: C, shown in your weather station project; embedded systems, demonstrated in your line-following robot; C++, with C++ code; MATLAB, listed in your skills. Missing: communication, not mentioned. The posting asks for an engineer or master's in embedded systems, which you have with your microcontrollers and real-time operating systems modules. C++ is a plus, and you have it.
> *Highlight your communication skills in your application.*

### p10 × o14 · weak

> **You have strong C++ but lack experience with Unreal Engine and networking.**
> Matched: C++, demonstrated in your robot project and code. Missing: Unreal Engine and networking, not shown in your profile. The posting asks for experience with Unreal Engine, shown in a project, and you have not provided any evidence of this. Level: The posting does not specify a level, so this is unknown.
> *Add a project or experience with Unreal Engine to your profile.*

### p11 × o10 · partial

> **Your background matches the posting's requirements.**
> Matched: Cypress, shown in your internship; Python, API tests with pytest; Jira, reported bugs; JavaScript, used in your projects; Postman, listed in your skills. Missing: Playwright, not in your profile. Level: you have relevant experience and are a junior, fitting the posting.
> *Apply for the role, highlighting your experience with Cypress and Python.*

### p11 × o30 · strong

> **Your background matches the posting's requirements.**
> Matched: Selenium, claimed in your skills list; Cypress, demonstrated with regression tests; API design, shown in Python tests; Postman, claimed in your skills list; Jira, demonstrated in bug tracking; Python, demonstrated in API tests; JavaScript, demonstrated in your repository; Agile, claimed in your skills list; SQL, claimed in your skills list. Level: you are a QA intern, which fits the posting's requirements for a young graduate. Nice-to-haves: your first automation experience is a plus.
> *Apply for the internship, highlighting your experience with Cypress and Python.*

### p11 × o01 · partial

> **You have most of the required skills, but lack some backend development experience.**
> Matched: Python, shown in your project ('Wrote API tests in Python with pytest and the requests library'). SQL and databases, listed in your skills. Level: you are a QA intern, which fits the posting's requirements. Missing: REST API and FastAPI, PostgreSQL, and Git. AWS, Docker, and cloud computing are nice-to-haves, not required.
> *Highlight your API testing experience and add backend development projects to your portfolio.*

### p12 × o20 · strong

(no agent explanation: rules)

### p12 × o19 · partial

> **Vous avez la plupart des compétences requises, mais manquez de Symfony.**
> Matched: PHP, Laravel, MySQL, Git, Docker, et JavaScript, tous démontrés ou listés. Vous manquez de Symfony, qui est requis. Le niveau semble correspondre. Un plus serait Docker, mais vous en avez déjà une connaissance.
> *Appuyez sur votre expérience Laravel et montrez votre flexibilité en proposant de vous former rapidement à Symfony.*

### p12 × o21 · weak

> **Votre profil manque de l'expérience requise en data engineering et big data.**
> Vous avez démontré des compétences en SQL, notamment avec MySQL et PHPUnit. Cependant, l'offre demande une première expérience avec Spark ou un outil de traitement distribué, ainsi qu'un master en big data ou data engineering. Vous êtes actuellement en licence professionnelle, ce qui ne correspond pas à l'expérience demandée. Les compétences en cloud computing, comme AWS ou GCP, sont également manquantes.
> *Obtenez une expérience en data engineering et en big data avant de postuler.*

### p13 × o21 · strong

> **Votre profil correspond bien à l'offre de stage en data engineering.**
> Vous avez démontré des compétences en Python, SQL et Apache Spark, ainsi que l'expérience requise avec Apache Airflow. Vous êtes étudiante en master Big Data et ingénierie des données, ce qui correspond à l'offre. Les compétences en cloud computing et Scala sont mentionnées mais manquent. Niveau : correspond.
> *N'oubliez pas de souligner vos compétences en Apache Spark et Airflow dans votre candidature.*

### p13 × o12 · partial

> **Vous avez les compétences clés, mais manquez d’expérience en ETL.**
> Matched: Apache Spark, Airflow, Python, SQL, et Data engineering, tous listés ou démontrés. Level: Le poste demande un master et 6 mois à 2 ans d’expérience, mais votre formation est en cours. ETL et cloud computing manquent à votre profil.
> *Obtenez plus d’expérience en ETL pour être plus compétitif.*

### p13 × o25 · partial

> **Vous avez les bases nécessaires mais manquez d'expérience en data science.**
> Manquantes : data science, scikit-learn, machine learning. Vous avez des compétences en Python, pandas et SQL, mais manquez d'expérience en data science. Niveau : votre formation en master Big Data et vos expériences en Python et SQL correspondent à l'offre. Tableau et Power BI sont mentionnés mais manquent de détails.
> *Ajoutez des projets ou des expériences en data science à votre CV.*

### p14 × o16 · partial

> **Vous avez les compétences techniques nécessaires, mais manquez d’expérience en support informatique.**
> Matched: Windows administration et Active Directory, prouvées par l'installation et la gestion des comptes dans Active Directory. Réseaux, prouvés par la configuration de switchs Cisco et la certification CCNA. Niveau: le profil ne précise pas de niveau d'expérience, mais l'offre accepte des profils juniors. IT support, manquant: aucune expérience en support informatique n'est listée.
> *Incluez une expérience ou un stage en support informatique dans votre candidature.*

### p14 × o23 · partial

(no agent explanation: rules)

### p14 × o08 · partial

> **Vous manquez d'expérience avec Splunk et des attaques courantes, mais avez les compétences nécessaires en réseau.**
> Matched: Python, prouvé par votre CV. Networking, prouvé par votre expérience et certification. Level: l'offre n'indique pas de niveau précis. Nice-to-haves manquants: CTF experience, Splunk, knowledge of common attack techniques. Cybersecurity, prouvé par votre formation, mais pas explicitement mentionné dans l'offre.
> *Incluez des exemples de votre travail avec Splunk et des attaques courantes dans votre candidature.*

### p14 × o06 · weak

> **Votre Python est un atout, mais vous manquez de CI/CD et de Kubernetes.**
> Matched: Python, listé dans votre CV. CI/CD, Docker, Kubernetes, Infrastructure as Code et Linux manquants. Niveau: l'offre n'exige pas de diplôme spécifique, mais vous manquez de formation en cloud computing. Bash, un atout, est manquant.
> *Améliorez votre profil en ajoutant des compétences en CI/CD et Kubernetes.*

### p15 × o22 · partial

> **Vous avez la plupart des compétences requises, mais manquez de PostgreSQL.**
> Matched: Node.js, Vue.js, Docker, GitLab CI, JavaScript, MongoDB, TypeScript, démontrés dans vos projets et expériences. Express, API design, et PostgreSQL sont manquants. Le niveau de vos compétences correspond à l'offre. Vous pouvez postuler, mais assurez-vous d'avoir une expérience avec PostgreSQL.
> *Incluez une expérience ou un projet avec PostgreSQL dans votre profil pour renforcer votre candidature.*

### p15 × o13 · partial

> **Vous avez les compétences nécessaires pour ce stage de full-stack JavaScript.**
> Node.js, Express, MongoDB, Vue.js, et Docker sont tous présents dans votre profil. Vous avez également une formation en génie logiciel et du stage en développement full-stack. Le TypeScript est également une compétence que vous avez démontrée. Le React est le seul outil manquant, mais l'offre accepte Node.js ou React. Le niveau de formation et d'expérience vous correspondent bien.
> *N'oubliez pas de mentionner vos compétences en React dans votre candidature.*

### p15 × o03 · weak

> **Manque de React et HTML/CSS, mais niveau de Git et TypeScript convient.**
> Manque de React et TypeScript, nécessaires pour le poste. HTML et CSS, ainsi que le responsive design, manquent. Git, démontré, convient. Niveau de TypeScript démontré. Figma et tests unitaires à renforcer. Niveau de l'offre non spécifié.
> *Améliore tes compétences en React et HTML/CSS pour une meilleure adéquation.*

### p16 × o15 · strong

> **Vous avez les compétences clés pour ce stage Unity.**
> Matched: C#, Unity, et Git, tous démontrés par vos projets. UI/UX design, mentionné comme un plus, est seulement suggéré dans votre CV. Niveau: le stage n'exige pas de qualifications spécifiques, mais vous avez une formation en programmation et en infographie. Prochain pas: mettez en avant vos projets Unity dans votre candidature.
> *Insérez vos projets Unity dans votre candidature.*

### p16 × o14 · partial

> **Vous avez les bases de C++ et l'intention d'apprendre Unreal Engine.**
> Matched: C++, listé dans votre CV. À renforcer: Unreal Engine, mentionné comme une envie d'apprendre. Manquant: aucune expérience avec Unreal Engine. Le niveau semble approprié, mais il n'est pas clair. Vous avez les compétences de base en C++ et l'intention d'apprendre Unreal Engine, mais vous manquez d'expérience avec Unreal Engine.
> *Ajoutez une expérience ou un projet avec Unreal Engine à votre CV.*

### p16 × o29 · weak

> **Votre C# est solide, mais vous manquez d'expérience back-end.**
> Matched: C#, montré dans plusieurs projets. Missing: ASP.NET, API design, SQL Server, unit-testing, Azure, Angular. Niveau: votre CV ne mentionne pas d'expérience en back-end. L'offre est pour des étudiants en master ou école d'ingénieurs en informatique, et vous avez des cours en programmation et infographie.
> *Incluez des projets back-end dans votre portfolio.*

### p17 × o24 · strong

> **Votre expérience en Java et Spring Boot correspond bien à l’offre.**
> Matched: REST APIs, Java, Spring Boot, unit-testing, SQL, Jenkins. Level: vous avez un stage en Java et Spring Boot, ce qui correspond bien à l'offre. Scrum est mentionné mais sans preuve. Docker et Angular sont manquants. Niveau: vous êtes un étudiant en fin d'études, ce qui convient à l'offre.
> *Incluez des exemples de vos projets Spring Boot dans votre candidature.*

### p17 × o04 · partial

> **Votre expérience en Java et Spring Boot est solide, mais vous manquez de SQL.**
> Matched: Java, Spring Boot, REST APIs, et développement back-end. Niveau: vous avez un stage et des expériences en Java et Spring Boot. SQL et code review manquent. Scrum est faible mais accepté par l'offre.
> *Améliorez vos compétences en SQL et ajoutez des expériences en code review à votre CV.*

### p17 × o31 · partial

> **Vous avez les bases pour ce stage, mais manquez de Python et Django.**
> Matched: Backend development, REST APIs, API design, SQL, Git. Missing: Python, Django, PostgreSQL, test automation, Flask, FastAPI, Docker. Level: vous êtes un étudiant en informatique, ce qui correspond à l'offre. Les Python et Django sont nécessaires, mais manquent à votre profil.
> *Incluez des projets Python et Django dans votre profil pour renforcer votre candidature.*

