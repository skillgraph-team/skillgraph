"""Reading a certificate's fields from its text (M12.2): title, issuer, date, credential
link and id. Fixed rules, English and French; a best guess the user can correct.

    fields = read_fields(text, recipient="Sam Example")
    fields.title, fields.issuer, fields.issued_on, fields.credential_url, fields.credential_id

- **Title:** the words after the longest completion phrase on a line ("has successfully
  completed", "for completing", "a validé et obtenu le certificat"…), without filler such
  as "the online, non-credit Professional Certificate" (`LEAD_INS`) or a run-on ("course
  administered by…"); nothing left: the next line. No phrase: the first line that is none
  of a generic heading ("Certificate of Completion"), a greeting or award line ("This is
  to certify that", "Congratulations, …"), a date, a link, a label ("Instructors …"), an
  issuer's name or the student's own name (`recipient`, the profile's display name); a
  line that looks like a person's name ("Sam Example") only if nothing else is left.
  Checked against 14 issuers' layouts (tests/fixtures/certificates/layouts.py).
- **Issuer:** a well-known issuer named in the text (`KNOWN_ISSUERS`), else the words after
  "issued by" / "délivré par" (up to " on " / " le ").
- **Date:** the first date written as `2024-03-05`, `March 5, 2024`, `5 March 2024` or
  `12 mars 2025`, as an ISO date. Numeric dates like 03/05/2024 are skipped: the day and
  month order is ambiguous.
- **Credential link:** the first `http(s)://` address. **Id:** the value after a label like
  "Credential ID", "Certificate number" or "Numéro de certificat".
Matching ignores case and accents.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

KNOWN_ISSUERS = (
    "Coursera", "Udemy", "edX", "OpenClassrooms", "Amazon Web Services", "AWS", "Google",
    "Microsoft", "NVIDIA", "Cisco", "Oracle", "IBM", "Meta", "freeCodeCamp", "LinkedIn Learning",
    "DataCamp", "Codecademy", "Udacity", "HackerRank", "Kaggle", "Salesforce", "Red Hat",
    "CompTIA", "The Linux Foundation", "Scrum.org",
)  # fmt: skip
COMPLETION_PHRASES = (
    "for demonstrating competence in the completion of", "in the completion of",
    "for the successful completion of", "for the completion of", "upon completion of",
    "has successfully completed the course", "has successfully completed", "has completed",
    "successfully completed", "for completing the course", "for completing",
    "for successfully completing", "a suivi avec succes le cours", "a suivi avec succes",
    "a reussi le cours", "a reussi", "pour avoir suivi le cours", "pour avoir suivi",
    "successfully completed and received a passing grade in",
    "has successfully cleared the assessment for the skill", "cleared the assessment for",
    "has completed the following course", "a valide et obtenu le certificat",
    "a obtenu le certificat",
)  # fmt: skip
"""The longest one found on a line wins (`_after_phrase`)."""
LEAD_INS = tuple(
    re.compile(pattern)
    for pattern in (
        r"^(?:the|an?) online,? non-credit (?:professional certificate|specialization|course)",
        r"^(?:the )?(?:[\w.-]+ )*requirements (?:to be|and has been) recognized as(?: an?\b)?",
        r"^and received a passing grade in",
        r"^the following (?:course|courses|track|program)s?",
        r"^the assessment for the skill",
        r"^the (?:course|program|programme|track|specialization)\b",
        r"^(?:le|la) (?:cours|parcours|programme|formation)\b",
        r"^the$",
    )
)
"""Filler between a completion phrase and the course name (folded text)."""
RUN_ON = re.compile(
    r"\s+(?:course\s+)?(?:administered|offered|authorized|delivered) by\b.*$|\.\s.*$"
)
"""Where a title written inside a sentence ends."""
NOT_A_TITLE = re.compile(
    r"^(?:congratulations|this is to certify|this certifies|this certificate is awarded"
    r"|awarded to|presented to|is hereby awarded|certifie que|decernee? a|instructors?\b"
    r"|date\b|length\b|certificate (?:no|url|number|id)|verify|validation number"
    r"|course completed on|id\s*:)"
)
"""Lines that start like a greeting, an award formula or a label: never the title."""
_DATE_WORDS = re.compile(
    r"^(?:\d+|on|le|at|am|pm|utc|[a-z]{3}\.?|january|february|march|april|may|june|july"
    r"|august|september|october|november|december|janvier|fevrier|mars|avril|mai|juin"
    r"|juillet|aout|septembre|octobre|novembre|decembre)$"
)
GENERIC_HEADINGS = (
    "certificate", "certificate of completion", "certificate of achievement",
    "certificate of accomplishment", "certificate of participation", "certification",
    "certificate of competency", "certificate of competence", "certificate of attendance",
    "certificate of excellence", "certificat de competence", "attestation de competence",
    "certificate of course completion", "statement of accomplishment",
    "verified certificate of achievement", "verified certificate",
    "attestation", "attestation de reussite", "attestation de formation",
    "attestation de suivi", "certificat", "certificat de reussite",
)  # fmt: skip
"""Headings that say what the document is, not what it's about: never the title."""
ISSUED_BY = re.compile(r"(?:issued by|delivre par|offered by)\s+(.+?)(?:\s+(?:on|le)\s+.*)?$")
URL = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
CREDENTIAL_ID = re.compile(
    r"(?:credential id|certificate id|certificate (?:no\.?|number)|license (?:no\.?|number)"
    r"|numero de certificat|n° de certificat|identifiant)\s*[:#]?\s*([A-Za-z0-9][A-Za-z0-9-]{3,})"
)
MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}  # fmt: skip
_MONTH = "|".join(MONTHS)
DATES = (
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),  # year, month, day
    re.compile(rf"\b({_MONTH})\s+(\d{{1,2}}),?\s+(\d{{4}})\b"),  # month, day, year
    re.compile(rf"\b(\d{{1,2}})(?:er)?\s+({_MONTH})\s+(\d{{4}})\b"),  # day, month, year
)


@dataclass(frozen=True)
class CertificateFields:
    title: str
    issuer: str | None
    issued_on: str | None
    """ISO date, e.g. `2024-03-05`."""
    credential_url: str | None
    credential_id: str | None


def fold(text: str) -> str:
    """Lower case without accents, one character for one, so positions still match."""
    return "".join(unicodedata.normalize("NFD", char)[0].lower()[:1] or char for char in text)


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _title(lines: list[str], recipient: str | None) -> str:
    for n, line in enumerate(lines):
        rest = _after_phrase(line)
        if rest is None:
            continue
        if rest:
            return rest
        if n + 1 < len(lines):
            return lines[n + 1]
    candidates = [line for line in lines if not _never_title(line, recipient)]
    for line in candidates:
        if not _looks_like_a_name(line):
            return line
    if candidates:
        return candidates[0]
    return lines[0] if lines else ""


def _after_phrase(line: str) -> str | None:
    """The course name after the line's longest completion phrase ("" if it ends the line);
    None without a phrase."""
    folded = fold(line)
    found = [(len(p), folded.find(p)) for p in COMPLETION_PHRASES if p in folded]
    if not found:
        return None
    length, at = max(found)
    start = at + length
    changed = True
    while changed:
        changed = False
        rest = fold(line[start:]).lstrip(" :,.")
        start = len(line) - len(rest)
        for lead_in in LEAD_INS:
            match = lead_in.match(rest)
            if match and match.end() > 0:
                start += match.end()
                changed = True
                break
    title = line[start:]
    run_on = RUN_ON.search(fold(title))
    if run_on:
        title = title[: run_on.start()]
    return title.strip(" :,.")


def _never_title(line: str, recipient: str | None) -> bool:
    folded = fold(line).strip(" :,.!")
    return (
        folded in GENERIC_HEADINGS
        or folded in {fold(name) for name in KNOWN_ISSUERS}
        or bool(NOT_A_TITLE.match(folded))
        or bool(URL.search(line))
        or all(_DATE_WORDS.match(word) for word in re.findall(r"[a-z0-9]+", folded))
        or (bool(recipient and recipient.strip()) and fold(recipient or "").strip() == folded)
    )


def _looks_like_a_name(line: str) -> bool:
    """Two to four capitalised words, nothing else ("Sam Example", "Marie-Claire Dupont")."""
    words = line.split()
    return 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-ZÀ-Ý][\w'’.-]*", w) for w in words)


def _issuer(text: str, lines: list[str]) -> str | None:
    folded = fold(text)
    found = [
        (folded.find(fold(name)), name)
        for name in KNOWN_ISSUERS
        if re.search(rf"(?<!\w){re.escape(fold(name))}(?!\w)", folded)
    ]
    if found:
        return min(found)[1]
    for line in lines:
        match = ISSUED_BY.search(fold(line))
        if match:
            return line[match.start(1) : match.end(1)].strip(" .,")
    return None


def _date(text: str) -> str | None:
    folded = fold(text)
    candidates: list[tuple[int, date]] = []
    for kind, pattern in enumerate(DATES):
        for match in pattern.finditer(folded):
            a, b, c = match.groups()
            try:
                if kind == 0:
                    day = date(int(a), int(b), int(c))
                elif kind == 1:
                    day = date(int(c), MONTHS[a], int(b))
                else:
                    day = date(int(c), MONTHS[b], int(a))
            except ValueError:
                continue
            candidates.append((match.start(), day))
    return min(candidates)[1].isoformat() if candidates else None


def read_fields(text: str, recipient: str | None = None) -> CertificateFields:
    """`recipient`: the student's display name, so their own name is never the title."""
    lines = _lines(text)
    url = URL.search(text)
    credential = CREDENTIAL_ID.search(fold(text))
    return CertificateFields(
        title=_title(lines, recipient),
        issuer=_issuer(text, lines),
        issued_on=_date(text),
        credential_url=url.group(0).rstrip(".,") if url else None,
        credential_id=text[credential.start(1) : credential.end(1)] if credential else None,
    )
