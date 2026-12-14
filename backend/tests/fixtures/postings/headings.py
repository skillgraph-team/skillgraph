"""Made-up internship postings with the section headings common in English and French
postings (checked 2026-12-14: US university employer forms, big-tech "Minimum/Preferred
qualifications", start-up wording, French "Compétences requises/souhaitées"). Every company
and requirement is invented. Before the fix, the English ones gave no required skill at all.
"""

POSTINGS = {
    "us-university-form": """Software Engineering Intern
Key Responsibilities
- Build internal dashboards with React and TypeScript.
Required Qualifications
- Currently pursuing a degree in Computer Science.
- Experience with Python and SQL.
Preferred Qualifications
- Familiarity with Docker and AWS.""",
    "big-tech": """Data Engineering Intern
Minimum qualifications:
Currently enrolled in a Bachelor's degree in Computer Science or a related field.
Experience with Java or Python.
Preferred qualifications:
Experience with Apache Spark or Kafka.""",
    "startup": """Backend Intern
What you'll do
Ship features in our Go services.
What we’re looking for
Solid knowledge of PostgreSQL and Linux.
Must have: Git
Nice-to-have: Kubernetes, Terraform""",
    "french": """Stage Développeur Full Stack
Description du poste
Développement de nouvelles fonctionnalités en Vue.js.
Compétences requises
PHP, Symfony, MySQL
Compétences souhaitées
Docker, Redis
Qualifications
Étudiant en Master informatique""",
}
