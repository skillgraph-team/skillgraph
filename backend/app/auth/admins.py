"""Grants or removes platform admin (D-023), on the server only; there is no API for it.

cd backend && uv run python -m app.auth.admins grant someone@example.com
cd backend && uv run python -m app.auth.admins revoke someone@example.com
cd backend && uv run python -m app.auth.admins list
"""

import argparse
import sys

from sqlalchemy import select

from app.db.models import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Grant or remove platform admin.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("grant", "revoke"):
        sub.add_parser(name).add_argument("email")
    sub.add_parser("list")
    args = parser.parse_args()

    from app.db.session import SessionLocal  # here, so --help needs no database

    with SessionLocal() as session:
        if args.cmd == "list":
            for user in session.scalars(select(User).where(User.is_platform_admin.is_(True))):
                print(user.email)
            return
        found = session.scalar(select(User).where(User.email == args.email.strip().lower()))
        if found is None:
            sys.exit(f"no account with the email {args.email}")
        found.is_platform_admin = args.cmd == "grant"
        session.commit()
        print(f"{found.email}: platform admin = {found.is_platform_admin}")


if __name__ == "__main__":
    main()
