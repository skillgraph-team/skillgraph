"""Profile history (M12.7, D-046). The service: app/services/profile_history.py.

GET /profile/history?page=1&page_size=20 → 200 `{items, total, page, page_size}`, newest
first. Each item: `skill_id`, `change` (added / removed / changed), `cause` (rebuild /
new_source / resync / assessment / correction), status and confidence before and after,
`status_move` / `confidence_move` (up / down / null), `evidence` (type, source_id,
judgement, reason_code), `build_id` (one rebuild), `created_at`. Codes only: the screen
words them. `page_size` 1-50.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services.profile_history import HistoryPage, list_history

router = APIRouter(prefix="/profile/history", tags=["profile"])


@router.get("")
def get_history(
    user: CurrentUser,
    session: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> HistoryPage:
    return list_history(session, user, page=page, page_size=page_size)
