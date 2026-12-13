"""Recognising a LinkedIn "Save to PDF" export (M12.5, D-043) from its extracted text.

    is_linkedin_export(text)  # True: keep it as a `linkedin_pdf` source, read like a CV

An export is recognised only when all three of LinkedIn's marks are there, so a normal CV
that links to its LinkedIn page is never mistaken for one:
1. the side column's skills heading on its own line: "Top Skills" or "Principales
   compétences";
2. a profile address, `linkedin.com/in/…`;
3. LinkedIn's page footer on its own line: "Page 1 of 2" or "Page 1 sur 2".

The export's sections (Summary, Experience, Education, Certifications…) are then read by
the CV finder like any CV's; its headings are in `app/skills/cv_finder.py`. We never
scrape LinkedIn: the student downloads the export and uploads it.

Untested on a real export: the made-up exports in tests follow LinkedIn's layout as
documented, in English and French only (CVs are en/fr, D-030).
"""

import re

from app.skills.normalize import normalize

SKILLS_HEADINGS = frozenset({"top skills", "principales competences"})
PROFILE_ADDRESS = re.compile(r"linkedin\.com/in/[\w-]+", re.IGNORECASE)
PAGE_FOOTER = re.compile(r"^\s*page \d+ (?:of|sur) \d+\s*$", re.IGNORECASE | re.MULTILINE)


def is_linkedin_export(text: str) -> bool:
    has_heading = any(normalize(line) in SKILLS_HEADINGS for line in text.splitlines())
    return has_heading and bool(PROFILE_ADDRESS.search(text)) and bool(PAGE_FOOTER.search(text))
