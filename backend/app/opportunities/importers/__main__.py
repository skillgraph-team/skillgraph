"""Run an importer (M13.4), meant to be scheduled once a day (a cron job on the host):

    cd backend && uv run python -m app.opportunities.importers arbeitnow [--pages 3]

Fetches, normalizes, saves (app/opportunities/importers/base.py) and commits; prints the
counts. Then `python -m app.opportunities.extract --system agent` lets the Opportunity
Agent read the new postings, as for the curated ones.
"""

import argparse

import httpx

from app.opportunities.importers import arbeitnow
from app.opportunities.importers.base import import_postings


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.opportunities.importers")
    parser.add_argument("source", choices=["arbeitnow"])
    parser.add_argument("--pages", type=int, default=3, help="at most this many pages")
    args = parser.parse_args()

    from app.db.session import SessionLocal  # here, so --help needs no database

    with httpx.Client(base_url=arbeitnow.BASE_URL) as client:
        jobs = arbeitnow.fetch_jobs(client, max_pages=args.pages)
    postings = [p for p in map(arbeitnow.normalize, jobs) if p is not None]
    with SessionLocal() as session:
        counts = import_postings(session, args.source, postings)
        session.commit()
    print(f"{len(jobs)} jobs read, {len(postings)} kept: {counts.model_dump()}")


if __name__ == "__main__":
    main()
