"""Reading a portfolio website (M12.4, D-043): the home page and a few project pages.

    pages = read_portfolio("https://sam.example/", SafeFetcher(client))
    pages[0].sections   # [Section(heading="Booking app", text="Built a booking app…")]

How it works:
1. robots.txt first (`SafeFetcher.robots`): if it forbids the home page, nothing is read
   (`RobotsDisallowedError`).
2. The home page is fetched safely (`app/ingestion/safe_fetch.py`) and parsed with
   BeautifulSoup (`parse_page`): scripts, styles, menus, headers, footers and forms are
   dropped; each heading (h1–h4) starts a section, and the paragraphs, list items and
   captions under it are its text, one per line. A section with no text is dropped.
3. Links on the same site whose address or words look like projects ("project", "work",
   "portfolio", "projet", "réalisation"…) are followed, in page order, until
   `MAX_PAGES` pages are read. A link robots.txt forbids, or a page that fails, is
   skipped; only the home page has to work. At most `MAX_TRIES` links are tried and none
   is started after `MAX_SECONDS`. If the home page redirected to another site, that
   site's robots.txt is read too, and it is the one that applies to the links.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

from app.ingestion.safe_fetch import FetchError, Page, SafeFetcher
from app.skills.normalize import normalize

MAX_PAGES = 5
MAX_TRIES = 8
"""Project links tried at most (failed ones count), so a site of broken links can't keep
us fetching."""
MAX_SECONDS = 60.0
"""No new project page is started after this long: the request is waiting on us."""
HEADINGS = ("h1", "h2", "h3", "h4")
TEXT_TAGS = ("p", "li", "dd", "figcaption", "blockquote")
DROPPED = ("script", "style", "noscript", "nav", "header", "footer", "form", "svg", "template")
PROJECT_WORDS = (
    "project", "projects", "work", "works", "portfolio", "case",
    "projet", "projets", "realisation", "realisations", "travaux",
)  # fmt: skip


class RobotsDisallowedError(FetchError):
    """The site's robots.txt forbids reading its home page."""

    code = "portfolio_robots_disallowed"


@dataclass(frozen=True)
class Section:
    heading: str
    text: str


@dataclass(frozen=True)
class PortfolioPage:
    url: str
    title: str
    sections: list[Section]
    links: list[str]
    """Project-like links on the same site, absolute, in page order, without repeats."""


def _clean(text: str) -> str:
    return " ".join(text.split())


def _looks_like_projects(href: str, words: str) -> bool:
    path = normalize(urlsplit(href).path.replace("/", " ").replace("-", " ").replace("_", " "))
    found = set(path.split()) | set(normalize(words).split())
    return any(word in found for word in PROJECT_WORDS)


def _project_links(soup: BeautifulSoup, page_url: str) -> list[str]:
    host = urlsplit(page_url).hostname
    links: list[str] = []
    for anchor in soup.find_all("a", href=True):
        if not isinstance(anchor, Tag):
            continue
        href = urldefrag(urljoin(page_url, str(anchor["href"]))).url
        parts = urlsplit(href)
        if parts.scheme not in ("http", "https") or parts.hostname != host:
            continue
        if href != page_url and href not in links and _looks_like_projects(href, anchor.text):
            links.append(href)
    return links


def parse_page(page: Page) -> PortfolioPage:
    soup = BeautifulSoup(page.text, "html.parser")
    title = _clean(soup.title.get_text()) if soup.title else ""
    links = _project_links(soup, page.url)  # before dropping menus: "Projects" is often there
    for tag in soup.find_all(DROPPED):
        tag.decompose()

    sections: list[Section] = []
    heading, lines = "", list[str]()
    for tag in soup.find_all((*HEADINGS, *TEXT_TAGS)):
        if not isinstance(tag, Tag):
            continue
        text = _clean(tag.get_text(" "))
        if tag.name in HEADINGS:
            if lines:
                sections.append(Section(heading, "\n".join(lines)))
            heading, lines = text, []
        elif text and not (tag.name == "p" and tag.find_parent("li")):
            lines.append(text)
    if lines:
        sections.append(Section(heading, "\n".join(lines)))

    return PortfolioPage(url=page.url, title=title, sections=sections, links=links)


def read_portfolio(
    url: str, fetcher: SafeFetcher, *, clock: Callable[[], float] = time.monotonic
) -> list[PortfolioPage]:
    started = clock()
    robots = fetcher.robots(url)
    if not robots.can_fetch(url):
        raise RobotsDisallowedError
    home = parse_page(fetcher.page(url))
    if urlsplit(home.url).netloc != urlsplit(url).netloc:  # redirected to another site
        robots = fetcher.robots(home.url)
        if not robots.can_fetch(home.url):
            raise RobotsDisallowedError
    pages, seen, tried = [home], {home.url}, 0
    for link in home.links:
        if len(pages) >= MAX_PAGES or tried >= MAX_TRIES:
            break
        if clock() - started > MAX_SECONDS:
            break
        if link in seen or not robots.can_fetch(link):
            continue
        seen.add(link)
        tried += 1
        try:
            pages.append(parse_page(fetcher.page(link)))
        except FetchError:
            continue
    return pages
