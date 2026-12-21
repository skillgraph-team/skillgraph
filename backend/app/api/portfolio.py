"""Portfolio website import (M12.4, D-043). The service: app/services/portfolio_imports.py.

POST /sources/portfolio {"url": "https://sam.example/"} → 200 the portfolio source
  403 portfolio_consent_required   the user hasn't agreed yet (PUT /profile/portfolio-consent)
  422 portfolio_address_refused    not a public http(s) address (SSRF guard)
  422 portfolio_robots_disallowed  the site's robots.txt forbids reading it
  422 portfolio_not_html           the address isn't a web page
  422 portfolio_too_large          a page is over the size cap
  502 portfolio_unreachable        the site didn't answer, or answered with an error
"""

from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.current_user import CurrentUser
from app.api.sources import SourceOut
from app.db.session import DbSession
from app.ingestion.safe_fetch import TIMEOUT_SECONDS, FetchError, FetchFailedError, SafeFetcher
from app.services import portfolio_imports, usage

router = APIRouter(prefix="/sources", tags=["sources"])


class PortfolioImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    url: str = Field(min_length=1, max_length=2000)


def get_portfolio_fetcher() -> Iterator[SafeFetcher]:
    """One fetcher per request. Tests replace this with one on saved pages."""
    with httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False) as client:
        yield SafeFetcher(client)


@router.post("/portfolio")
def import_portfolio(
    body: PortfolioImportIn,
    user: CurrentUser,
    session: DbSession,
    fetcher: Annotated[SafeFetcher, Depends(get_portfolio_fetcher)],
) -> SourceOut:
    try:
        source = portfolio_imports.import_portfolio(session, user, body.url, fetcher=fetcher)
    except portfolio_imports.PortfolioConsentRequiredError as error:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": error.code}) from None
    except FetchFailedError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail={"code": error.code}) from None
    except FetchError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"code": error.code}
        ) from None
    usage.count(session, "source_added")
    session.commit()
    return SourceOut.model_validate(source)
