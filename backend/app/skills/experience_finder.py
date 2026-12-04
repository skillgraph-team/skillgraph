"""Finds skills in an experience entry the user typed into their profile (M4.11, D-033).

`find_in_experience(role, description, index, experience_id=...)` matches the role and
each sentence of the description like a CV's experience section (app/skills/matching.py)
and returns one `cv_experience` finding per sentence naming skills. Same type as the CV
section, so the judgement (M4.4) applies the same test: concrete work or vague mention.

Location: `{"typed": true, "experience_id": ..., "field": "role" | "description",
"line": n}`, the line counted inside that field: the evidence says it was typed in the
app, not read from a CV. A quote's language falls back to the whole entry's.
"""

from app.ingestion.language import detect_language
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote, quote_language, sentences, skills_in


def find_in_experience(
    role: str, description: str, index: SkillIndex, *, experience_id: str
) -> list[Finding]:
    entry_language = detect_language(f"{role}\n{description}")
    findings = []
    for field, text in (("role", role), ("description", description)):
        for line_number, raw_line in enumerate(text.split("\n"), start=1):
            line = raw_line.strip()
            for _, sentence in sentences(line) if line else []:
                found = skills_in(sentence, index, in_skills_list=False)
                if not found:
                    continue
                quote = cut_quote(sentence, found[0][1])
                findings.append(
                    Finding(
                        type="cv_experience",
                        quote=quote,
                        location={
                            "typed": True,
                            "experience_id": experience_id,
                            "field": field,
                            "line": line_number,
                        },
                        language=quote_language(quote, entry_language),
                        skill_ids=[skill_id for skill_id, _ in found],
                    )
                )
    return findings
