"""Entry point of the backend: creates the FastAPI app and registers its endpoints.

Run it with `uv run uvicorn app.main:app --reload` from the `backend/` folder, as one
process (D-035: background runs live in this process's threads).

At startup, runs left `running` by a previous process are marked `failed` /
`interrupted` (M5.7): their threads died with it.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api import (
    account,
    admin,
    assessments,
    attempts_sharing,
    auth,
    candidates,
    certificates,
    cohort_analytics,
    cohorts,
    confirmations,
    contact_requests,
    contacts,
    education,
    employer_postings,
    experience,
    github,
    github_consent,
    institution_links,
    matches,
    next_commit,
    notifications,
    opportunities,
    organizations,
    plans,
    portfolio,
    portfolio_consent,
    profile,
    profile_history,
    projects,
    report,
    resync,
    roles,
    runs,
    sharing,
    skills,
    sources,
)
from app.config import get_settings
from app.db.session import DbSession, SessionLocal
from app.security_headers import add_security_headers
from app.services.background_runs import end_interrupted_runs
from app.services.plans import PlanLimitReachedError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        end_interrupted_runs(SessionLocal)
    except OperationalError:
        logger.warning("database unreachable at startup: interrupted runs not checked")
    yield


app = FastAPI(title="SkillGraph API", lifespan=lifespan)
add_security_headers(app, https=get_settings().cookie_secure)


@app.exception_handler(PlanLimitReachedError)
def plan_limit_reached(_: Request, error: PlanLimitReachedError) -> JSONResponse:
    """Any endpoint over a plan limit (M16.1): 403 with the limit, so the screen can say
    which one and when it resets."""
    detail = {
        "code": error.code,
        "limit": error.limit,
        "max": error.max,
        "used": error.used,
        "resets_at": error.resets_at.isoformat() if error.resets_at else None,
    }
    return JSONResponse(status_code=403, content={"detail": detail})


app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(education.router)
app.include_router(experience.router)
app.include_router(projects.router)
app.include_router(sources.router)
app.include_router(github.router)
app.include_router(github_consent.router)
app.include_router(certificates.router)
app.include_router(portfolio.router)
app.include_router(portfolio_consent.router)
app.include_router(resync.router)
app.include_router(profile_history.router)
app.include_router(plans.router)
app.include_router(sharing.router)
app.include_router(attempts_sharing.router)
app.include_router(institution_links.router)
app.include_router(account.router)
app.include_router(skills.router)
app.include_router(runs.router)
app.include_router(opportunities.router)
app.include_router(matches.router)
app.include_router(next_commit.router)
app.include_router(roles.router)
app.include_router(notifications.router)
app.include_router(report.router)
app.include_router(assessments.router)
app.include_router(organizations.router)
app.include_router(employer_postings.router)
app.include_router(candidates.router)
app.include_router(cohorts.router)
app.include_router(cohort_analytics.router)
app.include_router(confirmations.router)
app.include_router(contacts.router)
app.include_router(contact_requests.router)
app.include_router(admin.router)


@app.get("/health")
def health(session: DbSession) -> JSONResponse:
    """Answers if the server is running and says whether the database is reachable.

    Used by CI, Docker and hosting checks: 200 when everything works, 503 when the
    database can't be reached.
    """
    try:
        session.execute(text("SELECT 1"))
    except OperationalError:
        return JSONResponse({"status": "error", "database": "unreachable"}, status_code=503)
    return JSONResponse({"status": "ok", "database": "ok"})
