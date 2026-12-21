"""Security headers on every answer, the API's and the website's (audit fix, 2026-12).

- `X-Content-Type-Options: nosniff`: the browser trusts the declared type, so an uploaded
  file can never run as a script.
- `Referrer-Policy: no-referrer`: one-time links carry their token in the address
  (`/reset-password?token=…`, `/verify-email`, `/unsubscribe`); with this the token is
  never sent to another site in the `Referer` header when the page links out.
- `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'`: no other
  site can show SkillGraph in a frame (clickjacking).
- `Strict-Transport-Security` only when `COOKIE_SECURE` is on, i.e. the site is on HTTPS.

    add_security_headers(app, https=settings.cookie_secure)
"""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
}
HSTS = "max-age=31536000"


def add_security_headers(app: FastAPI, *, https: bool) -> None:
    headers = HEADERS | ({"Strict-Transport-Security": HSTS} if https else {})

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        return response
