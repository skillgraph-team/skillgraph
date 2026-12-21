"""The safe fetcher for addresses users give us (M12.4): public addresses only (no SSRF),
redirects checked hop by hop, HTML only, a size cap, and robots.txt respected. No network:
httpx's MockTransport answers, and a fake resolver stands in for DNS.
"""

import httpx
import pytest

from app.ingestion.safe_fetch import (
    MAX_BYTES,
    AddressRefusedError,
    FetchFailedError,
    NotHtmlError,
    SafeFetcher,
    TooLargeError,
)

DNS = {
    "portfolio.example": ["93.184.216.34"],
    "sneaky.example": ["10.0.0.5"],
    "mixed.example": ["93.184.216.34", "192.168.1.10"],
}
HTML = {"content-type": "text/html; charset=utf-8"}


def resolve(host: str) -> list[str]:
    return DNS.get(host, [])


def fetcher(handler: httpx.MockTransport) -> SafeFetcher:
    return SafeFetcher(httpx.Client(transport=handler), resolve=resolve)


def ok(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/robots.txt":
        return httpx.Response(404)
    return httpx.Response(200, headers=HTML, text="<h1>Projects</h1>")


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/",
        "http://127.0.0.1/",
        "http://10.1.2.3/",
        "http://172.16.0.1/",
        "http://192.168.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://0.0.0.0/",
        "http://sneaky.example/",
        "http://mixed.example/",
        "http://unknown.example/",
        "ftp://portfolio.example/",
        "file:///etc/passwd",
        "http://user:pass@portfolio.example/",
        "http://portfolio.example:8080/",
    ],
)
def test_refuses_addresses_that_are_not_public_web_pages(url: str) -> None:
    with pytest.raises(AddressRefusedError):
        fetcher(httpx.MockTransport(ok)).page(url)


def test_fetches_a_public_page() -> None:
    page = fetcher(httpx.MockTransport(ok)).page("https://portfolio.example/")
    assert page.url == "https://portfolio.example/"
    assert "Projects" in page.text


def test_a_redirect_to_a_private_address_is_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "portfolio.example":
            return httpx.Response(302, headers={"location": "http://169.254.169.254/"})
        return ok(request)

    with pytest.raises(AddressRefusedError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")


def test_a_public_redirect_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "/new"})
        return ok(request)

    page = fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/old")
    assert page.url == "https://portfolio.example/new"


def test_too_many_redirects_fail() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "/again"})

    with pytest.raises(FetchFailedError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")


def test_only_html_pages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF")

    with pytest.raises(NotHtmlError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")


def test_a_page_over_the_size_cap_is_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=HTML, content=b"a" * (MAX_BYTES + 1))

    with pytest.raises(TooLargeError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")


def test_an_error_status_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with pytest.raises(FetchFailedError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")


def test_robots_txt() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        return ok(request)

    robots = fetcher(httpx.MockTransport(handler)).robots("https://portfolio.example/")
    assert robots.can_fetch("https://portfolio.example/projects")
    assert not robots.can_fetch("https://portfolio.example/private/cv")


def test_no_robots_txt_allows_everything() -> None:
    robots = fetcher(httpx.MockTransport(ok)).robots("https://portfolio.example/")
    assert robots.can_fetch("https://portfolio.example/anything")


def test_connects_to_the_checked_address_not_the_name_again() -> None:
    """Audit fix (DNS rebinding, T-425): the request goes to the IP that was checked; the
    name travels as the Host header and the TLS server name."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok(request)

    page = fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/work")
    [request] = seen
    assert request.url.host == "93.184.216.34" and request.url.path == "/work"
    assert request.headers["host"] == "portfolio.example"
    assert request.extensions["sni_hostname"] == "portfolio.example"
    assert page.url == "https://portfolio.example/work"


def test_an_error_or_a_non_html_page_is_refused_before_its_body_is_read() -> None:
    read: list[bool] = []

    class Body(httpx.SyncByteStream):
        def __iter__(self):  # type: ignore[no-untyped-def]
            read.append(True)
            yield b"%PDF-"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "application/pdf"}, stream=Body())

    with pytest.raises(NotHtmlError):
        fetcher(httpx.MockTransport(handler)).page("https://portfolio.example/")
    assert read == []
