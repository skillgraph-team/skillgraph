# What the Profile Agent adds to the rules (messy CVs)

| | Right | Wrong | Missed | Precision | Recall |
|---|---|---|---|---|---|
| Rules alone | 44 | 0 | 26 | 1.0 | 0.629 |
| With the agent, run 1 | 67 | 2 | 3 | 0.971 | 0.957 |
| With the agent, run 2 | 65 | 1 | 5 | 0.985 | 0.929 |
| With the agent, run 3 | 66 | 1 | 4 | 0.985 | 0.943 |

Answered by: {'gemini:gemini-3.5-flash-lite': 25}

## Skills the agent added

| Run | CV | Skill | Verdict | Quote |
|---|---|---|---|---|
| 1 | m01 | code-review | right | we kept all our code on github and every change was read by another person before it was merged |
| 1 | m01 | python | right | last summer i helped my uncles shop, they had everything on paper so i made them a small program in pyhton that keeps the stock in a sqlite file and prints a warning when something runs out. |
| 1 | m01 | rust | right | i also know a bit of java from the uni and i want to learn rust this year |
| 1 | m01 | version-control | arguable | we kept all our code on github and every change was read by another person before it was merged |
| 1 | m02 | ci-cd | right | - Every push now builds the app and runs the checks by itself before it goes online |
| 1 | m02 | rest-api | arguable | - Wired the page to the booking service (JSON over HTTP) |
| 1 | m03 | excel | right | Made a spreadsheet for the shop rota, with formulas that add up the hours. |
| 1 | m04 | aws | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 1 | m04 | docker | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 1 | m04 | grafana | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 1 | m04 | infrastructure-as-code | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 1 | m04 | kubernetes | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 1 | m04 | monitoring | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 1 | m04 | terraform | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 1 | m05 | etl | right | MSc student, statistics and data thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows student job at the library: every monday i pull the loan numbers out of the… |
| 1 | m05 | llms | right | MSc student, statistics and data thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows student job at the library: every monday i pull the loan numbers out of the… |
| 1 | m05 | machine-learning | right | MSc student, statistics and data thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows student job at the library: every monday i pull the loan numbers out of the… |
| 1 | m05 | rag | right | MSc student, statistics and data thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows student job at the library: every monday i pull the loan numbers out of the… |
| 1 | m05 | xgboost | wrong | MSc student, statistics and data thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows student job at the library: every monday i pull the loan numbers out of the… |
| 1 | m06 | data-structures | wrong | - TP: algo en C, BDD (MySql, un peu d'Oracle), réseau |
| 1 | m06 | rest-api | arguable | - a l'aise avec Git, VScode, un peu de Postman pour tester les routes |
| 1 | m07 | agile | arguable | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 1 | m07 | ci-cd | right | Avant mon arrivée, tout était livré à la main ; maintenant la compilation, les tests et la mise en ligne se lancent seuls avec Jenkins à chaque modification. |
| 1 | m07 | containerization | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 1 | m07 | debugging | right | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 1 | m07 | microservices | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 1 | m07 | scrum | right | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 1 | m07 | test-automation | arguable | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 1 | m07 | unit-testing | right | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 1 | m08 | ios | arguable | Conseiller de vente, magasin de téléphonie (2024) : accueil des clients, réglage des téléphones Android et iPhone, objectifs dépassés de 12 %. |
| 1 | m08 | networking | right | BTS SIO 1re année : cours de réseaux, installation de Windows Server sur une machine virtuelle, câblage de la salle, configuration d'un switch Cisco. |
| 2 | m01 | code-review | right | we kept all our code on github and every change was read by another person before it was merged |
| 2 | m01 | python | right | last summer i helped my uncles shop, they had everything on paper so i made them a small program in pyhton that keeps the stock in a sqlite file and prints a warning when something runs out. |
| 2 | m01 | rust | right | i also know a bit of java from the uni and i want to learn rust this year |
| 2 | m03 | excel | right | Made a spreadsheet for the shop rota, with formulas that add up the hours. |
| 2 | m04 | aws | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 2 | m04 | docker | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 2 | m04 | grafana | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 2 | m04 | infrastructure-as-code | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 2 | m04 | kubernetes | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 2 | m04 | monitoring | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 2 | m04 | terraform | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 2 | m05 | etl | right | student job at the library: every monday i pull the loan numbers out of the database with SQL queries, tidy them and load them in another table that feeds the charts the director looks at (Power BI) |
| 2 | m05 | llms | right | hackathon 2025 - bot that answers questions about the university rules, it first looks up the right paragraphs in the pdfs and gives them to GPT to write the answer |
| 2 | m05 | machine-learning | right | thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows |
| 2 | m05 | rag | right | hackathon 2025 - bot that answers questions about the university rules, it first looks up the right paragraphs in the pdfs and gives them to GPT to write the answer |
| 2 | m06 | data-structures | wrong | - TP: algo en C, BDD (MySql, un peu d'Oracle), réseau |
| 2 | m06 | rest-api | arguable | - a l'aise avec Git, VScode, un peu de Postman pour tester les routes |
| 2 | m07 | agile | arguable | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 2 | m07 | ci-cd | right | Avant mon arrivée, tout était livré à la main ; maintenant la compilation, les tests et la mise en ligne se lancent seuls avec Jenkins à chaque modification. |
| 2 | m07 | containerization | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 2 | m07 | debugging | right | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 2 | m07 | microservices | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 2 | m07 | scrum | right | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 2 | m07 | test-automation | arguable | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 2 | m08 | ios | arguable | Conseiller de vente, magasin de téléphonie (2024) : accueil des clients, réglage des téléphones Android et iPhone, objectifs dépassés de 12 %. |
| 2 | m08 | networking | right | BTS SIO 1re année : cours de réseaux, installation de Windows Server sur une machine virtuelle, câblage de la salle, configuration d'un switch Cisco. |
| 3 | m01 | code-review | right | we kept all our code on github and every change was read by another person before it was merged |
| 3 | m01 | python | right | last summer i helped my uncles shop, they had everything on paper so i made them a small program in pyhton that keeps the stock in a sqlite file and prints a warning when something runs out. |
| 3 | m01 | rust | right | i also know a bit of java from the uni and i want to learn rust this year |
| 3 | m01 | version-control | arguable | we kept all our code on github and every change was read by another person before it was merged |
| 3 | m03 | excel | right | Made a spreadsheet for the shop rota, with formulas that add up the hours. Built my own gaming PC. |
| 3 | m04 | aws | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 3 | m04 | docker | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 3 | m04 | grafana | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 3 | m04 | infrastructure-as-code | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 3 | m04 | kubernetes | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 3 | m04 | monitoring | right | Final year project - moved our department's grading app from one old server into containers, wrote the files that create the machines so they can be rebuilt from scratch, and put up dashboards with alerts when it is slow. |
| 3 | m04 | terraform | right | Tech: Dockr, Kubernets, Terrafrom, AWS (EC2,S3), Linux/Ubuntu, Grafna, bash scripting, YAML |
| 3 | m05 | etl | right | student job at the library: every monday i pull the loan numbers out of the database with SQL queries, tidy them and load them in another table that feeds the charts the director looks at (Power BI) |
| 3 | m05 | llms | right | hackathon 2025 - bot that answers questions about the university rules, it first looks up the right paragraphs in the pdfs and gives them to GPT to write the answer |
| 3 | m05 | machine-learning | right | thesis: predicting which patients miss their appointment. cleaned 3 years of records (pandas), tried logistic regression and boosted trees in sklearn, the final one caught 71% of no-shows |
| 3 | m05 | rag | right | hackathon 2025 - bot that answers questions about the university rules, it first looks up the right paragraphs in the pdfs and gives them to GPT to write the answer |
| 3 | m06 | data-structures | wrong | - TP: algo en C, BDD (MySql, un peu d'Oracle), réseau |
| 3 | m06 | rest-api | arguable | - a l'aise avec Git, VScode, un peu de Postman pour tester les routes |
| 3 | m07 | agile | arguable | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 3 | m07 | ci-cd | right | Avant mon arrivée, tout était livré à la main ; maintenant la compilation, les tests et la mise en ligne se lancent seuls avec Jenkins à chaque modification. |
| 3 | m07 | containerization | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 3 | m07 | debugging | right | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 3 | m07 | microservices | right | À l'école, projet de groupe : un service découpé en plusieurs petites applications indépendantes qui communiquent entre elles, chacune dans son conteneur Docker. |
| 3 | m07 | scrum | right | Nous travaillons par périodes de deux semaines, avec un point debout chaque matin et une rétrospective. |
| 3 | m07 | test-automation | arguable | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 3 | m07 | unit-testing | right | J'ai ajouté des écrans, corrigé des bugs signalés par les conseillers et écrit des petits programmes qui vérifient chaque fonction automatiquement avec JUnit. |
| 3 | m08 | ios | arguable | Conseiller de vente, magasin de téléphonie (2024) : accueil des clients, réglage des téléphones Android et iPhone, objectifs dépassés de 12 %. |
| 3 | m08 | networking | right | BTS SIO 1re année : cours de réseaux, installation de Windows Server sur une machine virtuelle, câblage de la salle, configuration d'un switch Cisco. |
