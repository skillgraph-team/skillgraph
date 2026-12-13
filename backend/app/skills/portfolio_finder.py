"""Finds skills in a portfolio website's pages (M12.4, D-043, System A: fixed rules).

`find_in_portfolio(pages, index)` reads the pages saved on a `portfolio` source
(`details["pages"]`, from app/ingestion/portfolio_pages.py) and returns one
`portfolio_project` finding per section heading or sentence that names skills, matched
like CV prose (app/skills/matching.py). `portfolio_project` is a work type, judged by the
same test as a CV project: concrete work supports, a vague mention is weak (M4.4).

Location: `{"url": <page address>, "heading": <section heading>, "field": "heading" |
"text", "line": n}`, the line counted inside the section's text. A quote's language falls
back to the whole portfolio's.
"""

from typing import Any

from app.ingestion.language import detect_language
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote, quote_language, sentences, skills_in


def find_in_portfolio(pages: list[dict[str, Any]], index: SkillIndex) -> list[Finding]:
    all_text = "\n".join(
        f"{s['heading']}\n{s['text']}" for page in pages for s in page.get("sections", [])
    )
    language = detect_language(all_text) if all_text.strip() else "other"
    findings: list[Finding] = []
    for page in pages:
        for section in page.get("sections", []):
            heading = section["heading"]
            parts = [("heading", 1, heading)] + [
                ("text", n, line) for n, line in enumerate(section["text"].split("\n"), start=1)
            ]
            for field, line_number, raw in parts:
                line = raw.strip()
                for _, sentence in sentences(line) if line else []:
                    found = skills_in(sentence, index, in_skills_list=False)
                    if not found:
                        continue
                    quote = cut_quote(sentence, found[0][1])
                    location = {"url": page["url"], "heading": heading, "field": field}
                    findings.append(
                        Finding(
                            type="portfolio_project",
                            quote=quote,
                            location=location | {"line": line_number},
                            language=quote_language(quote, language),
                            skill_ids=[skill_id for skill_id, _ in found],
                        )
                    )
    return findings
