"""Checking a certificate's credential link on the issuer's own site (M12.3, D-043, D-045).

    result = check_credential(url, holder="Sam Example", title="Python for Data Science",
                              fetcher=fetcher)
    result.status   # "checked" | "mismatch" | "unchecked"
    result.reason   # why: see REASONS below

Only the issuers in `ISSUERS` are supported (D-045): a link is accepted only when it is
`https`, its host is one of the issuer's hosts and its path looks like a credential page.
Anything else is refused without any request (`unsupported_issuer`), so a user can't make
us open an arbitrary address (GLOSSARY: SSRF). The page is read with `SafeFetcher` (public
addresses only, timeouts, size limit, robots.txt), and a redirect must stay on the same
issuer's hosts.

How a page matches (fixed rules, accents and case ignored):
- **name:** every word of the holder's name (2+ letters) appears as a whole word on the
  page, in any order ("Example Sam" matches "Sam Example");
- **title:** at least `TITLE_SHARE` of the certificate title's words (3+ letters) appear.
The page's visible text and its `<title>` and `og:`/`description` meta tags are read,
since some issuers put the holder and course there.

Outcome: both match → `checked`; the page was read but one doesn't → `mismatch`; the page
couldn't be read, or there is nothing to compare → `unchecked` (as if never checked).
"""

import re
from dataclasses import dataclass
from typing import Literal

import httpx
from bs4 import BeautifulSoup

from app.ingestion.certificate_fields import fold
from app.ingestion.safe_fetch import FetchError, SafeFetcher

TITLE_SHARE = 0.8
NAME_WORD_MIN = 2
TITLE_WORD_MIN = 3


@dataclass(frozen=True)
class Issuer:
    key: str
    hosts: tuple[str, ...]
    path: re.Pattern[str]


ISSUERS = (
    Issuer("credly", ("www.credly.com", "credly.com"), re.compile(r"^/badges/[\w-]+/?")),
    Issuer(
        "coursera",
        ("www.coursera.org", "coursera.org"),
        re.compile(
            r"^/(verify|share|account/accomplishments/(verify|certificate|specialization))/"
        ),
    ),
    Issuer("udemy", ("www.udemy.com", "udemy.com"), re.compile(r"^/certificate/UC-[\w-]+/?")),
)

Status = Literal["checked", "mismatch", "unchecked"]
REASONS = (
    "matched",  # checked
    "name_differs",  # mismatch
    "title_differs",  # mismatch
    "unsupported_issuer",  # unchecked: not one of ISSUERS, refused without a request
    "no_link",  # unchecked: the certificate has no credential link
    "no_name",  # unchecked: the user hasn't given their name in the profile
    "robots_disallowed",  # unchecked: the issuer's robots.txt forbids the page
    "unreachable",  # unchecked: the site didn't answer, an error, not HTML, too large
)


@dataclass(frozen=True)
class CheckResult:
    status: Status
    reason: str
    issuer: str | None = None


def find_issuer(url: str) -> Issuer | None:
    """The supported issuer this credential link belongs to, or None."""
    try:
        parsed = httpx.URL(url.strip())
    except httpx.InvalidURL:
        return None
    if parsed.scheme != "https" or parsed.userinfo or parsed.port not in (None, 443):
        return None
    host = (parsed.host or "").lower()
    for issuer in ISSUERS:
        if host in issuer.hosts and issuer.path.match(parsed.path):
            return issuer
    return None


def page_words(html: str) -> list[str]:
    """The folded words of a page's visible text and its describing meta tags."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    parts = [soup.get_text(" ")]
    for meta in soup.find_all("meta"):
        key = str(meta.get("property") or meta.get("name") or "").lower()
        if key.startswith("og:") or key in ("description", "twitter:title"):
            parts.append(str(meta.get("content") or ""))
    return _words(" ".join(parts))


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", fold(text))


def name_matches(holder: str, words: set[str]) -> bool:
    wanted = [w for w in _words(holder) if len(w) >= NAME_WORD_MIN]
    return bool(wanted) and all(w in words for w in wanted)


def title_matches(title: str, words: set[str]) -> bool:
    wanted = [w for w in _words(title) if len(w) >= TITLE_WORD_MIN]
    if not wanted:
        return False
    found = sum(1 for w in wanted if w in words)
    return found / len(wanted) >= TITLE_SHARE


def check_credential(
    url: str | None, *, holder: str | None, title: str, fetcher: SafeFetcher
) -> CheckResult:
    if not url:
        return CheckResult("unchecked", "no_link")
    issuer = find_issuer(url)
    if issuer is None:
        return CheckResult("unchecked", "unsupported_issuer")
    if not holder or not holder.strip():
        return CheckResult("unchecked", "no_name", issuer.key)
    try:
        if not fetcher.robots(url).can_fetch(url):
            return CheckResult("unchecked", "robots_disallowed", issuer.key)
        page = fetcher.page(url)
    except FetchError:
        return CheckResult("unchecked", "unreachable", issuer.key)
    if find_issuer(page.url) is not issuer:
        # Redirected off the issuer's credential pages (another site, or another page of
        # the same site, such as a forum profile showing the same name and title).
        return CheckResult("unchecked", "unsupported_issuer", issuer.key)
    words = set(page_words(page.text))
    if not name_matches(holder, words):
        return CheckResult("mismatch", "name_differs", issuer.key)
    if not title_matches(title, words):
        return CheckResult("mismatch", "title_differs", issuer.key)
    return CheckResult("checked", "matched", issuer.key)
