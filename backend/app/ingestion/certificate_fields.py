"""Reading a certificate's fields from its text (M12.2): title, issuer, date, credential
link and id. Fixed rules, English and French; a best guess the user can correct.

    fields = read_fields(text)
    fields.title, fields.issuer, fields.issued_on, fields.credential_url, fields.credential_id

- **Title:** the words after a completion phrase ("has successfully completed", "for
  completing", "a suivi avec succès le cours", "a réussi"…), on the same line or, when
  the phrase ends the line, the next line. None found: the first line that isn't a generic
  heading like "Certificate of Completion" (`GENERIC_HEADINGS`).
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
)  # fmt: skip
GENERIC_HEADINGS = (
    "certificate", "certificate of completion", "certificate of achievement",
    "certificate of accomplishment", "certificate of participation", "certification",
    "certificate of competency", "certificate of competence", "certificate of attendance",
    "certificate of excellence", "certificat de competence", "attestation de competence",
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


def _title(lines: list[str]) -> str:
    for n, line in enumerate(lines):
        folded = fold(line)
        for phrase in COMPLETION_PHRASES:
            at = folded.find(phrase)
            if at < 0:
                continue
            rest = line[at + len(phrase) :].strip(" :,.")
            if rest:
                return rest
            if n + 1 < len(lines):
                return lines[n + 1]
    for line in lines:
        if fold(line).strip(" :,.!") not in GENERIC_HEADINGS:
            return line
    return lines[0] if lines else ""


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


def read_fields(text: str) -> CertificateFields:
    lines = _lines(text)
    url = URL.search(text)
    credential = CREDENTIAL_ID.search(fold(text))
    return CertificateFields(
        title=_title(lines),
        issuer=_issuer(text, lines),
        issued_on=_date(text),
        credential_url=url.group(0).rstrip(".,") if url else None,
        credential_id=text[credential.start(1) : credential.end(1)] if credential else None,
    )
