"""Finds skills in an uploaded certificate (M12.2, System A: fixed rules, no AI).

`find_in_certificate(title, text, index, link_status=...)` returns `certificate` findings:
the title when it names skills (the usual case: "Python for Data Science"), else each
line of the certificate's text that names skills. A certificate is a claim type: judged
`supports` when it's about the skill (evidence model §3.2), never more than claimed.

Location: `{"field": "title" | "text", "line": n, "link_status": ...}`. `link_status`
(`none` / `unchecked` / `checked` / `mismatch`, D-043) is copied from the source, so the
rules can judge a checked or mismatched link (app/skills/judge.py) without the source.
"""

from app.ingestion.language import detect_language
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.matching import cut_quote, quote_language, skills_in


def _finding(line: str, field: str, number: int, language: str, link_status: str,
             skill_ids: list[str], first: str) -> Finding:  # fmt: skip
    quote = cut_quote(line, first)
    return Finding(
        type="certificate",
        quote=quote,
        location={"field": field, "line": number, "link_status": link_status},
        language=quote_language(quote, language),
        skill_ids=skill_ids,
    )


def find_in_certificate(
    title: str, text: str, index: SkillIndex, *, link_status: str
) -> list[Finding]:
    language = detect_language(f"{title}\n{text}")
    found = skills_in(title, index, in_skills_list=False)
    if found:
        ids = [skill_id for skill_id, _ in found]
        return [_finding(title.strip(), "title", 1, language, link_status, ids, found[0][1])]
    findings = []
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        found = skills_in(line, index, in_skills_list=False) if line else []
        if found:
            ids = [skill_id for skill_id, _ in found]
            findings.append(_finding(line, "text", number, language, link_status, ids, found[0][1]))
    return findings
