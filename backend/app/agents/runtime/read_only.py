"""A database session that can only read (M5.2). Tools get one of these, never a normal
session, so no tool can write to the database.

Two layers:
- `ReadOnlySession` refuses, in Python, any flush with new, changed or deleted rows, and
  any ORM `insert` / `update` / `delete` statement (`ReadOnlyViolationError`).
- `read_only_session(engine)`, the one to use outside tests, also starts the database
  transaction as `READ ONLY`, so PostgreSQL itself rejects writes, even raw SQL. It
  never commits.

Tests build `ReadOnlySession(bind=<test connection>)` instead, because the test
transaction has already begun and can't be switched to read-only.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, event, text
from sqlalchemy.orm import ORMExecuteState, Session


class ReadOnlyViolationError(Exception):
    """Something tried to write through a read-only session."""


class ReadOnlySession(Session):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(autoflush=False, **kwargs)
        event.listen(self, "before_flush", _refuse_flush)
        event.listen(self, "do_orm_execute", _refuse_writes)


def _refuse_flush(session: Session, *args: Any) -> None:
    if session.new or session.dirty or session.deleted:
        raise ReadOnlyViolationError("tools may not add, change or delete rows")


def _refuse_writes(state: ORMExecuteState) -> None:
    if state.is_insert or state.is_update or state.is_delete:
        raise ReadOnlyViolationError("tools may not run insert, update or delete")


@contextmanager
def read_only_session(engine: Engine) -> Iterator[ReadOnlySession]:
    session = ReadOnlySession(bind=engine)
    try:
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session
    finally:
        session.rollback()
        session.close()
