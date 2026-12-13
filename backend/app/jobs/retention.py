"""Delete data past its keeping time (docs/design/sharing.md §4), for the host's scheduler:

    cd backend && uv run python -m app.jobs.retention

Daily. Today: organizations' views of student profiles (`profile_listed`,
`profile_viewed` audit entries), kept 12 months. Commits and prints what it deleted.
"""

import argparse

from app.services.sharing import delete_old_views


def main() -> None:
    argparse.ArgumentParser(prog="python -m app.jobs.retention").parse_args()

    from app.db.session import SessionLocal  # here, so --help needs no database

    with SessionLocal() as session:
        deleted = delete_old_views(session)
        session.commit()
    print(f"profile view entries deleted: {deleted}")


if __name__ == "__main__":
    main()
