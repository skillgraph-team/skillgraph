"""New-match notifications and the weekly digest (M13.10), for the host's scheduler:

    cd backend && uv run python -m app.jobs.notifications notify [--hours 24] [--agent]
    cd backend && uv run python -m app.jobs.notifications digest

`notify` (daily, after the importer): postings that arrived in the last `--hours`;
`--agent` lets the Matching Agent check strong candidates (needs an LLM configured).
`digest` (weekly): emails students who chose it. Both commit and print what they did.
"""

import argparse
from datetime import UTC, datetime, timedelta

from app.config import get_settings
from app.services.notifications import notify_new_matches, send_digests


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.jobs.notifications")
    sub = parser.add_subparsers(dest="cmd", required=True)
    notify = sub.add_parser("notify")
    notify.add_argument("--hours", type=int, default=24)
    notify.add_argument("--agent", action="store_true")
    sub.add_parser("digest")
    args = parser.parse_args()

    from app.db.session import SessionLocal  # here, so --help needs no database

    settings = get_settings()
    with SessionLocal() as session:
        if args.cmd == "notify":
            provider = None
            if args.agent:
                from app.llm.factory import build_provider

                provider = build_provider(settings)
            since = datetime.now(UTC) - timedelta(hours=args.hours)
            print(notify_new_matches(session, since=since, provider=provider).model_dump())
        else:
            print(f"{send_digests(session, settings)} digests sent")
        session.commit()


if __name__ == "__main__":
    main()
