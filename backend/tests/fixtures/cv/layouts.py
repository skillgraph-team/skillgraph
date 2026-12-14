"""Made-up CVs in common layouts, checked 2026-12-14 against public examples of each: Jake's
resume (LaTeX), the Europass CV, a French student CV, a LinkedIn "Save to PDF" export and
US career-centre headings. Everyone, every company and every address is invented; only the
headings, their order and the kind of lines follow each layout. Each one holds a trap the
rules got wrong before: a name that is a skill ("Ruby"), "R&D", a profile link, unknown
headings."""

JAKE = """Julia Martin
123-456-7890 | julia.martin@example.com | linkedin.com/in/jmartin | github.com/jmartin
Education
Example University
Bachelor of Science in Computer Science, Minor in Business Aug. 2021 – May 2025
Relevant Coursework: Data Structures, Algorithms, Databases, Operating Systems
Experience
Undergraduate Research Assistant June 2023 – Present
Example University R&D Lab
• Developed a REST API using FastAPI and PostgreSQL to store data from learning management systems
• Explored ways to visualize GitHub collaboration in a classroom setting
Projects
Gitlytics | Python, Flask, React, PostgreSQL, Docker June 2024 – Present
• Developed a full-stack web application using Flask serving a REST API with React as the frontend
Technical Skills
Languages: Java, Python, C/C++, SQL (Postgres), JavaScript, HTML/CSS, R
Frameworks: React, Node.js, Flask, JUnit, WordPress, FastAPI
Developer Tools: Git, Docker, Google Cloud Platform, VS Code, IntelliJ
Libraries: pandas, NumPy, Matplotlib"""

EUROPASS = """PERSONAL INFORMATION
Ruby Chen
Lyon, France
ruby.chen@example.com
WORK EXPERIENCE
06/2024 – 09/2024 Data analyst intern
Example Bank, Paris
Built weekly reports in Power BI and automated data cleaning with Python.
EDUCATION AND TRAINING
2022 – 2025 Bachelor in Computer Science
Example University
PERSONAL SKILLS
Mother tongue(s) French
Other language(s) English C1 C1 B2 B2 C1
Spanish A2
Digital skills
Python, SQL, Power BI, Excel, Git
Job-related skills
Agile project management (Scrum), technical writing"""

FRENCH = """Lucas Bernard
Étudiant en 3e année de licence informatique – recherche un stage de 2 mois
lucas.bernard@example.com | 06 00 00 00 00
COMPÉTENCES TECHNIQUES
Langages : Java, Python, C, JavaScript
Web : HTML, CSS, React, Node.js
Bases de données : MySQL, MongoDB
Outils : Git, Docker, Linux
EXPÉRIENCES PROFESSIONNELLES
Stagiaire développeur web – Example SAS (juin – août 2024)
Développement d'une application de réservation avec React et Node.js.
PROJETS RÉALISÉS
Application mobile de gestion de budget en Flutter et Firebase.
FORMATION
2022 – 2025 : Licence Informatique, Université Example
LANGUES
Anglais : C1 (TOEIC 945) – Espagnol : B1
CENTRES D'INTÉRÊT
Jeux vidéo, randonnée, Go (jeu de stratégie)"""

LINKEDIN = """Contact
lina.haddad@example.com
www.linkedin.com/in/lina-haddad-example (LinkedIn)
Top Skills
Python (Programming Language)
Machine Learning
SQL
Languages
English (Full Professional)
French (Native or Bilingual)
Certifications
AWS Certified Cloud Practitioner
Lina Haddad
Computer Science student | Data & AI
Algiers, Algeria
Summary
Third-year student interested in data engineering and machine learning.
Experience
Example Telecom
Data Engineering Intern
June 2024 - August 2024 (3 months)
Algiers, Algeria
Built ETL pipelines in Python and Apache Airflow; loaded data into PostgreSQL.
Education
Example University
Bachelor's degree, Computer Science · (2022 - 2025)
Page 1 of 1"""

US_HEADINGS = """Sam Rivera
sam.rivera@example.com
CORE COMPETENCIES
Network administration, Linux, Bash scripting, Cisco IOS
WORK HISTORY
IT Support Technician, Example College (2023 – present)
Configured Cisco switches and automated user onboarding with PowerShell.
LEADERSHIP EXPERIENCE
President, Example College Cybersecurity Club: organised CTF training with Wireshark.
RELEVANT COURSEWORK
Computer Networks, Network Security, Operating Systems
TECHNICAL PROFICIENCIES
Windows Server, Active Directory, VMware
AWARDS
Dean's List 2024"""

CORPUS = {
    "jake": JAKE,
    "europass": EUROPASS,
    "french": FRENCH,
    "linkedin": LINKEDIN,
    "us-headings": US_HEADINGS,
}
