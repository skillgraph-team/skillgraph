"""Reading a portfolio website (M12.4) from saved example pages. No network: the fetcher
answers from the files in tests/fixtures/portfolio/ (all made up).
"""

from pathlib import Path

import httpx
import pytest

from app.ingestion.portfolio_pages import (
    MAX_PAGES,
    MAX_SECONDS,
    MAX_TRIES,
    RobotsDisallowedError,
    parse_page,
    read_portfolio,
)
from app.ingestion.safe_fetch import Page, SafeFetcher

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "portfolio"
SITE = {
    "/": "home_en.html",
    "/projects": "projects_en.html",
}
ROBOTS = "User-agent: *\nDisallow: /private/\n"


def html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def site(pages: dict[str, str], robots: str = ROBOTS) -> SafeFetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text=robots)
        if path in pages:
            return httpx.Response(
                200, headers={"content-type": "text/html"}, text=html(pages[path])
            )
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return SafeFetcher(client, resolve=lambda host: ["93.184.216.34"])


def test_a_page_becomes_sections_under_its_headings() -> None:
    page = parse_page(Page("https://sam.example/", html("home_en.html")))
    assert page.title == "Sam Example · Portfolio"
    assert [(s.heading, s.text) for s in page.sections] == [
        ("Sam Example", "Front-end developer and computer science student."),
        (
            "Booking app",
            "Built a booking app with React and Firebase for a local gym.\n"
            "Wrote the payment flow in TypeScript.",
        ),
    ]  # no script, style, menu or footer text


def test_only_project_like_links_on_the_same_site() -> None:
    page = parse_page(Page("https://sam.example/", html("home_en.html")))
    assert page.links == ["https://sam.example/projects", "https://sam.example/private/projects"]


def test_reads_the_home_page_and_its_project_pages_within_robots_txt() -> None:
    pages = read_portfolio(
        "https://sam.example/", site(SITE | {"/private/projects": "home_fr.html"})
    )
    assert [p.url for p in pages] == ["https://sam.example/", "https://sam.example/projects"]
    assert pages[1].sections[0].heading == "Weather dashboard"


def test_a_french_page() -> None:
    page = parse_page(Page("https://camille.example/", html("home_fr.html")))
    assert tuple(s.heading for s in page.sections if "Django" in s.text) == (
        "Gestion de bibliothèque",
    )
    assert page.links == ["https://camille.example/realisations/blog"]


def test_a_home_page_robots_txt_forbids_is_refused() -> None:
    with pytest.raises(RobotsDisallowedError):
        read_portfolio("https://sam.example/", site(SITE, robots="User-agent: *\nDisallow: /\n"))


def test_at_most_max_pages() -> None:
    many = {"/": "home_en.html"} | {f"/projects/{n}": "projects_en.html" for n in range(10)}
    links = "".join(f'<a href="/projects/{n}">p</a>' for n in range(10))

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        body = html(many.get(request.url.path, "projects_en.html"))
        if request.url.path == "/":
            body = body.replace("<h1>", links + "<h1>", 1)
        return httpx.Response(200, headers={"content-type": "text/html"}, text=body)

    fetcher = SafeFetcher(
        httpx.Client(transport=httpx.MockTransport(handler)), resolve=lambda h: ["93.184.216.34"]
    )
    assert len(read_portfolio("https://sam.example/", fetcher)) == MAX_PAGES


def test_broken_links_and_slow_sites_stop_the_crawl() -> None:
    """Audit fix: failed project links didn't count, so a home page full of broken links
    made us fetch every one of them (up to 10 s each)."""
    links = "".join(f'<a href="/projects/{n}">p</a>' for n in range(30))
    fetched: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        fetched.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/":
            body = html("home_en.html").replace("<h1>", links + "<h1>", 1)
            return httpx.Response(200, headers={"content-type": "text/html"}, text=body)
        return httpx.Response(500)

    fetcher = SafeFetcher(
        httpx.Client(transport=httpx.MockTransport(handler)), resolve=lambda h: ["93.184.216.34"]
    )

    def tried() -> int:
        return len([p for p in fetched if p not in ("/", "/robots.txt")])

    read_portfolio("https://sam.example/", fetcher)
    assert tried() == MAX_TRIES

    fetched.clear()
    ticks = iter([0.0, 0.0, MAX_SECONDS + 1] + [MAX_SECONDS + 1] * 40)
    read_portfolio("https://sam.example/", fetcher, clock=lambda: next(ticks))
    assert tried() == 1


def test_a_redirect_to_another_site_reads_that_sites_robots_txt() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        host = request.headers["host"]
        if request.url.path == "/robots.txt":
            if host == "new.example":
                return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
            return httpx.Response(404)
        if host == "sam.example":
            return httpx.Response(301, headers={"location": "https://new.example/"})
        return httpx.Response(200, headers={"content-type": "text/html"}, text=html("home_en.html"))

    fetcher = SafeFetcher(
        httpx.Client(transport=httpx.MockTransport(handler)), resolve=lambda h: ["93.184.216.34"]
    )
    with pytest.raises(RobotsDisallowedError):
        read_portfolio("https://sam.example/", fetcher)
