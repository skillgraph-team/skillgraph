"""Fetching a web address a user gave us, safely (M12.4; GLOSSARY: SSRF, robots.txt).

    fetcher = SafeFetcher(httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False))
    page = fetcher.page("https://sam.example/")        # Page(url, text): checked HTML
    fetcher.robots("https://sam.example/").can_fetch("https://sam.example/work")

Every address is checked before each request, including every redirect hop:
1. `http` or `https`, no user name or password in it, port 80 / 443 (or none);
2. every IP address the name resolves to must be public (`ipaddress.is_global`), so
   `localhost`, private networks (10/8, 172.16/12, 192.168/16), link-local (cloud
   metadata at 169.254.169.254), IPv6 loopback and IPv4-mapped forms are all refused.
   A name that doesn't resolve is refused too.
Then: at most `MAX_REDIRECTS` redirects, HTML only (the status and type are checked
before the body is read), at most `MAX_BYTES` read (streamed, so a huge page is cut off,
not downloaded), and the client's timeout.

**Connecting to the checked address (DNS rebinding):** the request goes to the IP address
that was checked, not to the name, so a server that changes its DNS answer between the
check and the connection can't point us elsewhere. The name still travels as the `Host`
header and as the TLS server name (`sni_hostname`), so virtual hosts work and the
certificate is checked against the name. Build the client with `trust_env=False`: a proxy
from the environment would connect on our behalf and skip this. (T-425, closed by the
2026-12 audit fixes.)
"""

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.robotparser import RobotFileParser

import httpx

MAX_REDIRECTS = 3
MAX_BYTES = 1_000_000
TIMEOUT_SECONDS = 10.0
USER_AGENT = "SkillGraphBot/1.0 (reads a portfolio its owner asked us to read)"
HTML_TYPES = ("text/html", "application/xhtml+xml")

Resolver = Callable[[str], list[str]]


class FetchError(Exception):
    code = "portfolio_unreachable"


class AddressRefusedError(FetchError):
    """Not a public web address (SSRF guard)."""

    code = "portfolio_address_refused"


class FetchFailedError(FetchError):
    """The site didn't answer, answered with an error, or redirected too often."""

    code = "portfolio_unreachable"


class NotHtmlError(FetchError):
    code = "portfolio_not_html"


class TooLargeError(FetchError):
    code = "portfolio_too_large"


@dataclass(frozen=True)
class Page:
    url: str
    """The address the page was finally read from, after redirects."""
    text: str


@dataclass(frozen=True)
class Robots:
    parser: RobotFileParser

    def can_fetch(self, url: str) -> bool:
        return self.parser.can_fetch(USER_AGENT, url)


def _check_html(response: httpx.Response) -> None:
    if response.status_code >= 400:
        raise FetchFailedError
    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip()
    if content_type.lower() not in HTML_TYPES:
        raise NotHtmlError


def resolve_host(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return []
    return [str(info[4][0]) for info in infos]


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


class SafeFetcher:
    def __init__(self, client: httpx.Client, *, resolve: Resolver = resolve_host) -> None:
        self.client = client
        self.resolve = resolve

    def check(self, url: str) -> httpx.URL:
        """The parsed address, or `AddressRefusedError`."""
        return self._checked(url)[0]

    def _checked(self, url: str) -> tuple[httpx.URL, str]:
        """The parsed address and the checked IP address to connect to."""
        try:
            parsed = httpx.URL(url)
        except httpx.InvalidURL:
            raise AddressRefusedError from None
        if parsed.scheme not in ("http", "https") or parsed.userinfo or not parsed.host:
            raise AddressRefusedError
        if parsed.port not in (None, 80, 443):
            raise AddressRefusedError
        try:
            addresses = [str(ipaddress.ip_address(parsed.host))]
        except ValueError:
            addresses = self.resolve(parsed.host)
        if not addresses or not all(_is_public(a) for a in addresses):
            raise AddressRefusedError
        return parsed, addresses[0]

    def _get(self, url: str, *, html: bool) -> tuple[httpx.URL, httpx.Response, bytes]:
        """`html`: refuse an error status or a type other than HTML before reading."""
        current, address = self._checked(url)
        for _ in range(MAX_REDIRECTS + 1):
            request = self.client.build_request(
                "GET",
                current.copy_with(host=address),  # the checked IP, not the name again
                headers={"user-agent": USER_AGENT, "host": current.netloc.decode("ascii")},
                extensions={"sni_hostname": current.host},
            )
            try:
                response = self.client.send(request, stream=True, follow_redirects=False)
            except httpx.HTTPError:
                raise FetchFailedError from None
            try:
                if response.is_redirect and "location" in response.headers:
                    current, address = self._checked(
                        str(current.join(response.headers["location"]))
                    )
                    continue
                if html:
                    _check_html(response)
                return current, response, self._read(response)
            finally:
                response.close()
        raise FetchFailedError

    @staticmethod
    def _read(response: httpx.Response) -> bytes:
        body = bytearray()
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise TooLargeError
        return bytes(body)

    def page(self, url: str) -> Page:
        final, response, body = self._get(url, html=True)
        return Page(url=str(final), text=body.decode(response.encoding or "utf-8", "replace"))

    def robots(self, url: str) -> Robots:
        """The site's robots.txt rules. None there (4xx): everything is allowed."""
        parser = RobotFileParser()
        _, response, body = self._get(str(self.check(url).join("/robots.txt")), html=False)
        if 400 <= response.status_code < 500:
            parser.parse([])
        elif response.status_code >= 500:
            raise FetchFailedError
        else:
            parser.parse(body.decode("utf-8", "replace").splitlines())
        return Robots(parser)
