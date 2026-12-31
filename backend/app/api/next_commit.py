"""Your next commit (M19.1, D-052).

GET /next-commit → 200 {"suggestion": ..., "reason": ...}: one small change to one of the
caller's repositories, and how many of their good matches (open, strong or partial) it helps
with. `suggestion`: `change` (the text's key), `skill` (with its names in en / fr / ar),
`repo` (`source_id`, `name`, `url`), `helps`, `required`, `matches`, `examples` (at most 3
postings, `id` and `title`). Without one it is null and `reason` says why:
- `no_repos`: no GitHub repository imported
- `repos_not_read`: the profile wasn't built since the last import
- `no_matches`: not matched with any open posting yet
- `no_good_matches`: only weak matches
- `nothing`: no change on the list closes a gap in a repository it fits
Logic: app/services/next_commit.py.
"""

from fastapi import APIRouter

from app.api.current_user import CurrentUser
from app.db.session import DbSession
from app.services.next_commit import NextCommitView, get_next_commit

router = APIRouter(prefix="/next-commit", tags=["next-commit"])


@router.get("")
def read_next_commit(user: CurrentUser, session: DbSession) -> NextCommitView:
    return get_next_commit(session, user)
