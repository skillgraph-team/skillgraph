"""Made-up text of LinkedIn "Save to PDF" exports (M12.5), as `read_cv` extracts it: the
side column (Contact, Top Skills, Languages, Certifications) first, then the main part,
with LinkedIn's page footers. Everyone here is made up. CVs are English or French only.
"""

EXPORT_EN = """Contact
www.linkedin.com/in/sam-example-123
Top Skills
Python
Docker
FastAPI
Languages
English (Native or Bilingual)
Certifications
AWS Certified Cloud Practitioner
Sam Example
Computer science student
Lyon
Summary
Student looking for a backend internship.
Experience
Example Startup
Backend intern
Built REST endpoints with FastAPI and PostgreSQL for the team.
Page 1 of 2
Education
Example University
Bachelor's degree, Computer Science
Page 2 of 2"""

EXPORT_FR = """Coordonnées
www.linkedin.com/in/camille-exemple
Principales compétences
Python
Django
Langues
Français (Langue maternelle ou bilingue)
Certifications
Google Data Analytics
Camille Exemple
Étudiante en informatique
Résumé
À la recherche d'un stage en développement web.
Expérience
Exemple SARL
Stagiaire développeuse
Développement d'une application web en Django avec une base PostgreSQL.
Page 1 sur 1
Formation
Université Exemple
Licence, Informatique"""

CV_WITH_LINKEDIN_LINK = """Sam Example
linkedin.com/in/sam-example-123
Skills: Python, FastAPI, PostgreSQL and Docker.
Experience: intern at Example Startup, where I wrote REST endpoints for the team.
Page 1 of 1"""
