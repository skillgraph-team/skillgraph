"""Checking a credential link on the issuer's site (M12.3, D-045), on saved made-up pages
in tests/fixtures/credentials/. No network: the fetcher answers from those files.
"""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app.ingestion.credential_pages import check_credential, find_issuer
from app.ingestion.safe_fetch import SafeFetcher

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "credentials"
COURSERA = "https://www.coursera.org/verify/ABCD1234EFGH"
CREDLY = "https://www.credly.com/badges/0a1b2c3d-1111-2222-3333-444455556666"
Handler = Callable[[httpx.Request], httpx.Response]


def page(name: str) -> httpx.Response:
    text = (FIXTURES / name).read_text(encoding="utf-8")
    return httpx.Response(200, headers={"content-type": "text/html"}, text=text)


def fetcher(handler: Handler, requests: list[httpx.Request] | None = None) -> SafeFetcher:
    def record(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(record))
    return SafeFetcher(client, resolve=lambda host: ["93.184.216.34"])


def coursera(request: httpx.Request) -> httpx.Response:
    return page("coursera_verify.html")


def credly(request: httpx.Request) -> httpx.Response:
    return page("credly_badge.html")


@pytest.mark.parametrize(
    ("url", "issuer"),
    [
        (COURSERA, "coursera"),
        ("https://coursera.org/account/accomplishments/certificate/XYZ123", "coursera"),
        (CREDLY, "credly"),
        ("https://www.udemy.com/certificate/UC-1234abcd-5678/", "udemy"),
        ("http://www.coursera.org/verify/ABCD", None),  # https only
        ("https://www.coursera.org/learn/python", None),  # not a credential page
        ("https://coursera.org.evil.example/verify/ABCD", None),
        ("https://www.coursera.org:8443/verify/ABCD", None),
        ("https://169.254.169.254/latest/meta-data", None),
        ("not a link", None),
    ],
)
def test_only_supported_issuers_credential_pages(url: str, issuer: str | None) -> None:
    found = find_issuer(url)
    assert (found.key if found else None) == issuer


def test_a_matching_credential_is_checked() -> None:
    result = check_credential(
        COURSERA, holder="Sam Example", title="Python for Data Science", fetcher=fetcher(coursera)
    )
    assert (result.status, result.reason, result.issuer) == ("checked", "matched", "coursera")


def test_name_in_any_order_and_without_accents_and_meta_tags_count() -> None:
    result = check_credential(
        CREDLY,
        holder="EXEMPLE Camille",
        title="AWS Certified Cloud Practitioner",
        fetcher=fetcher(credly),
    )
    assert result.status == "checked"
    accents = check_credential(
        CREDLY, holder="Camille Exemplé", title="AWS Cloud Practitioner", fetcher=fetcher(credly)
    )
    assert accents.status == "checked"


def test_a_mismatched_name_fails() -> None:
    # "Someone Else" is only in a script on the page, which isn't read.
    for holder in ("Alex Other", "Someone Else", "Sam Examples"):
        result = check_credential(
            COURSERA, holder=holder, title="Python for Data Science", fetcher=fetcher(coursera)
        )
        assert (result.status, result.reason) == ("mismatch", "name_differs"), holder


def test_a_mismatched_title_fails() -> None:
    result = check_credential(
        COURSERA,
        holder="Sam Example",
        title="Machine Learning Specialization",
        fetcher=fetcher(coursera),
    )
    assert (result.status, result.reason) == ("mismatch", "title_differs")


def test_an_unsupported_domain_is_refused_without_a_request() -> None:
    requests: list[httpx.Request] = []
    for url in ("https://certificates.example/verify/1", "http://localhost/badges/1"):
        result = check_credential(
            url, holder="Sam Example", title="Python", fetcher=fetcher(coursera, requests)
        )
        assert (result.status, result.reason) == ("unchecked", "unsupported_issuer")
    assert requests == []


def test_nothing_to_compare_stays_unchecked() -> None:
    requests: list[httpx.Request] = []
    no_link = check_credential(None, holder="Sam", title="Python", fetcher=fetcher(coursera))
    no_name = check_credential(
        COURSERA, holder=" ", title="Python", fetcher=fetcher(coursera, requests)
    )
    assert (no_link.status, no_link.reason) == ("unchecked", "no_link")
    assert (no_name.status, no_name.reason) == ("unchecked", "no_name")
    assert requests == []


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx.Response(404),
        lambda request: httpx.Response(503),
        lambda request: httpx.Response(200, headers={"content-type": "application/pdf"}),
    ],
)
def test_a_page_that_cant_be_read_stays_unchecked(handler: Handler) -> None:
    result = check_credential(
        COURSERA, holder="Sam Example", title="Python for Data Science", fetcher=fetcher(handler)
    )
    assert (result.status, result.reason) == ("unchecked", "unreachable")


def test_robots_txt_is_respected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /verify/\n")
        return page("coursera_verify.html")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    result = check_credential(
        COURSERA,
        holder="Sam Example",
        title="Python for Data Science",
        fetcher=SafeFetcher(client, resolve=lambda host: ["93.184.216.34"]),
    )
    assert (result.status, result.reason) == ("unchecked", "robots_disallowed")


def test_a_redirect_off_the_issuer_is_not_trusted() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "www.coursera.org":
            return httpx.Response(302, headers={"location": "https://fake-issuer.example/c"})
        return page("coursera_verify.html")

    result = check_credential(
        COURSERA, holder="Sam Example", title="Python for Data Science", fetcher=fetcher(handler)
    )
    assert (result.status, result.reason) == ("unchecked", "unsupported_issuer")


def test_a_redirect_to_another_page_of_the_issuer_is_not_trusted() -> None:
    """Audit fix: only the host was checked after redirects, so a credential link that
    redirected to, say, a forum profile on the same site could pass as `checked`."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/verify/"):
            return httpx.Response(302, headers={"location": "https://www.coursera.org/forum/u/sam"})
        return page("coursera_verify.html")

    result = check_credential(
        COURSERA, holder="Sam Example", title="Python for Data Science", fetcher=fetcher(handler)
    )
    assert (result.status, result.reason) == ("unchecked", "unsupported_issuer")
