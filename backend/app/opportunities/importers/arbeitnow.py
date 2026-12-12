"""Arbeitnow importer (M13.4, D-022; docs/research/opportunity-sources.md).

Arbeitnow's public job board API needs no key: `GET /api/job-board-api?page=n`, up to
300 jobs a page, following `links.next`. Its page states no rate limit; it updates hourly
and asks commercial users to arrange a fee (fine for the pilot, to settle before a
commercial launch). We fetch at most `max_pages` pages a run, with a pause between them,
once a day.

`normalize(job)` keeps a job only if it is for students and juniors (an internship,
traineeship, working-student or junior/graduate/entry role, by its job types or title)
and written in English or French (what matching reads); it turns the HTML description
into text and adds "· Remote" to a remote job's place. Anything else gives None.
"""

import html
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

import httpx

from app.ingestion.language import detect_language
from app.opportunities.importers.base import ImportedPosting

BASE_URL = "https://www.arbeitnow.com"
PATH = "/api/job-board-api"
INTERNSHIP = re.compile(
    r"\b(intern(ship)?|trainee|praktikum|praktikant|werkstudent|working student|stage|"
    r"stagiaire|alternance|alternant|apprenti\w*)\b",
    re.IGNORECASE,
)
JUNIOR = re.compile(r"\b(junior|graduate|entry[- ]level|débutant|jeune diplômé)\b", re.IGNORECASE)
MAX_TEXT = 20_000


class _Text(HTMLParser):
    """HTML to plain text: block ends become line breaks."""

    BLOCKS = {"p", "br", "li", "div", "h1", "h2", "h3", "h4", "ul", "ol", "tr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text(markup: str) -> str:
    parser = _Text()
    parser.feed(markup)
    text = html.unescape("".join(parser.parts))
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)[:MAX_TEXT]


def fetch_jobs(
    client: httpx.Client, *, max_pages: int, pause: Callable[[], None] = lambda: time.sleep(2)
) -> list[dict[str, Any]]:
    """Up to `max_pages` pages of jobs, following the API's `links.next`."""
    jobs: list[dict[str, Any]] = []
    url: str | None = f"{PATH}?page=1"
    for page in range(max_pages):
        if url is None:
            break
        if page:
            pause()
        response = client.get(url, timeout=30)
        response.raise_for_status()
        body = response.json()
        jobs += body.get("data", [])
        url = (body.get("links") or {}).get("next")
    return jobs


def normalize(job: dict[str, Any]) -> ImportedPosting | None:
    title = str(job.get("title", "")).strip()
    types = " ".join(str(t) for t in job.get("job_types") or [])
    internship = bool(INTERNSHIP.search(types) or INTERNSHIP.search(title))
    if not (internship or JUNIOR.search(title) or JUNIOR.search(types)):
        return None
    description = plain_text(str(job.get("description", "")))
    language = detect_language(f"{title}\n{description}")
    if language not in ("en", "fr") or not description or not job.get("slug"):
        return None
    place = str(job.get("location") or "").strip()
    if job.get("remote") and "remote" not in place.lower():
        place = f"{place} · Remote" if place else "Remote"
    created = job.get("created_at")
    return ImportedPosting(
        external_id=str(job["slug"])[:200],
        title=title[:200],
        organization=str(job.get("company_name") or "")[:200] or "—",
        kind="internship" if internship else "job",
        location=place or None,
        description=description,
        language=language,
        url=str(job.get("url") or f"{BASE_URL}/view/{job['slug']}"),
        posted_on=datetime.fromtimestamp(int(created), UTC).date() if created else None,
    )
