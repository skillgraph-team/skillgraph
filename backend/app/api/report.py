"""The user's report (M8.4).

GET /report  → 200 the latest "Find internships" run of the caller (M8.3) and its report:
               - `run`: `id`, `status` (running / succeeded / failed / stopped),
                 `stop_reason`, `error`, `language`, `started_at`, `finished_at`, and
                 `agents_reached` (the agents sent a task so far, in order);
               - `report`: null until the run has succeeded; then `language`,
                 `postings_considered`, `read_by_agent` (how many postings the
                 Opportunity Agent read) and `matches`, strongest first. Each match has
                 the posting (`opportunity`), `category`, `headline` (in the run's
                 language), `gaps` and `recommendations` (each with the skill's `names`
                 in en / fr / ar), `rechecked`, and who did what (`requirements_by`,
                 `explained_by`, `advised_by`).
               404 `not_found`: the caller has never started "Find internships".
Start one with `POST /runs {"workflow": "find_internships"}`. Logic: app/services/report.py.
"""

from fastapi import APIRouter, HTTPException, status

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services.report import ReportNotFoundError, ReportView, latest_report

router = APIRouter(prefix="/report", tags=["report"])


@router.get("")
def get_report(user: CurrentUser, session: DbSession) -> ReportView:
    try:
        return latest_report(session, user)
    except ReportNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": error.code}) from None
