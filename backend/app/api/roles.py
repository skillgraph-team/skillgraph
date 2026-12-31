"""The roles the logged-in user most likely fits (M21.1, D-053).

GET /roles → 200, best first; [] without skills. Each role: `names` (en / fr / ar),
             `category` (strong / partial / weak, the same rule as a match),
             `required_matched` / `required_total`, `self_described_only` (D-051),
             the skills it asks for (`matched`, `to_strengthen`, `missing`, each with
             `importance`), and up to 3 of the user's open internships of that kind.
"""

from fastapi import APIRouter

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services import roles

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get("")
def list_roles(user: CurrentUser, session: DbSession) -> list[roles.RoleView]:
    return roles.likely_roles(session, user)
