"""Drafting and reviewing self-test questions with the Assessment Agent (M11.9), from the
command line. Drafts are `pending` and never drawn until approved here.

    cd backend
    # draft (needs a live model: LLM_MODE=live or record, see .env.example)
    uv run python -m app.assessments.review draft --skill python --difficulty medium --count 3
    uv run python -m app.assessments.review list [--skill python]
    uv run python -m app.assessments.review show <id>          # JSON, in the bank's format
    uv run python -m app.assessments.review edit <id> fixed.json --by "Lina"   # stays pending
    uv run python -m app.assessments.review approve <id> --by "Lina"
    uv run python -m app.assessments.review reject <id> --by "Lina"

Check a draft's answer key and its French before approving: an approved question can be
drawn in anyone's self-test. The work is in app/services/question_drafts.py.
"""

import argparse
import json
import sys
import uuid
from pathlib import Path

from app.agents.assessment import DraftQuestion
from app.services import question_drafts as drafts


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft and review self-test questions.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    drafting = sub.add_parser("draft", help="ask the Assessment Agent for new drafts")
    drafting.add_argument("--skill", required=True)
    drafting.add_argument("--difficulty", required=True, choices=["easy", "medium", "hard"])
    drafting.add_argument("--count", type=int, default=3)
    listing = sub.add_parser("list", help="pending drafts")
    listing.add_argument("--skill")
    show = sub.add_parser("show", help="one draft as JSON")
    show.add_argument("id", type=uuid.UUID)
    for name in ("approve", "reject"):
        deciding = sub.add_parser(name)
        deciding.add_argument("id", type=uuid.UUID)
        deciding.add_argument("--by", required=True, help="your name, kept with the decision")
    editing = sub.add_parser("edit", help="replace a draft's content with a JSON file")
    editing.add_argument("id", type=uuid.UUID)
    editing.add_argument("file", type=Path)
    editing.add_argument("--by", required=True)
    args = parser.parse_args()

    from app.db.session import SessionLocal  # here, so --help needs no database

    with SessionLocal() as session:
        try:
            if args.cmd == "draft":
                from app.llm.factory import build_client

                result = drafts.draft_questions(
                    session, args.skill, args.difficulty, args.count, build_client()
                )
                for q in result.saved:
                    print(f"pending  {q.id}  {q.prompt_en[:70]}")
                for c in result.corrections:
                    print(f"dropped  ({c['why']})  {c['prompt'][:70]}")
            elif args.cmd == "list":
                for q in drafts.list_drafts(session, args.skill):
                    print(f"{q.id}  {q.difficulty:<6}  {q.prompt_en[:70]}")
            elif args.cmd == "show":
                question = drafts.pending_draft(session, args.id)
                print(
                    json.dumps(drafts.as_draft(question).model_dump(), ensure_ascii=False, indent=2)
                )
            elif args.cmd in ("approve", "reject"):
                decide = drafts.approve if args.cmd == "approve" else drafts.reject
                q = decide(session, args.id, args.by)
                print(f"{q.status}  {q.id}")
            elif args.cmd == "edit":
                draft = DraftQuestion.model_validate_json(args.file.read_text(encoding="utf-8"))
                q = drafts.edit(session, args.id, draft, args.by)
                print(f"edited, still pending  {q.id}")
            session.commit()
        except (drafts.DraftError, ValueError) as error:
            sys.exit(f"{type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
