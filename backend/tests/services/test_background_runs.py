"""Tests for background runs (M5.7): a run started in the background finishes and its
progress can be read while it runs; a second run is refused; a crash and a restart both
end the run `failed`. Needs the test database.

The runs go through a real thread pool. A `PausingWorkflow` stops inside its second step
until the test lets it go, so the test can read the progress in between. While it's
paused the worker doesn't use the database, so the test and the worker never use the
test connection at the same time.
"""

import threading
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import JsonValue
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.runtime.messages import AgentMessage
from app.agents.runtime.orchestrator import Plan, PlanResult, PlanStep, run_plan
from app.db.models import AgentRun, User
from app.services import run_log
from app.services.background_runs import (
    BackgroundRuns,
    RunAlreadyActiveError,
    Workflow,
    WorkflowContext,
    end_interrupted_runs,
)
from tests.db.factories import make_user

WAIT = 5.0  # seconds; only reached if something is broken


class PausingWorkflow:
    """Two steps. The second one waits for `release` (after setting `reached`), and
    raises instead of answering if `crash` is set."""

    def __init__(self, *, crash: bool = False) -> None:
        self.reached = threading.Event()
        self.release = threading.Event()
        self.crash = crash
        self.contexts: list[WorkflowContext] = []

    def workflow(self) -> Workflow:
        return Workflow(name="test_workflow", system="multi_agent", run=self)

    def __call__(self, ctx: WorkflowContext) -> PlanResult:
        self.contexts.append(ctx)

        def first(_: AgentMessage) -> dict[str, JsonValue]:
            return {"ids": ["o1"]}

        def second(_: AgentMessage) -> dict[str, JsonValue]:
            self.reached.set()
            assert self.release.wait(WAIT), "the test never released the run"
            return {"best": "o1"}

        result = run_plan(
            Plan(
                steps=(
                    PlanStep(id="list", agent="opportunity", task="list", expected_schema="l_v1"),
                    PlanStep(id="match", agent="matching", task="match", expected_schema="m_v1"),
                )
            ),
            context={},
            language=ctx.language,
            runners={"opportunity": first, "matching": second},
            sleep=lambda _: None,
            run_id=ctx.run_id,
            on_step=ctx.on_step,
        )
        if self.crash:
            raise RuntimeError("bug after the plan")
        return result


@pytest.fixture
def session_factory(db_session: Session) -> Callable[[], Session]:
    """New sessions on the test connection: their commits only end a savepoint, so the
    test's rollback still undoes everything."""
    connection = db_session.connection()
    return lambda: Session(bind=connection, join_transaction_mode="create_savepoint")


@pytest.fixture
def runs(session_factory: Callable[[], Session]) -> Iterator[BackgroundRuns]:
    executor = ThreadPoolExecutor(max_workers=2)
    yield BackgroundRuns(session_factory, executor)
    executor.shutdown(wait=True)


@pytest.fixture
def user(db_session: Session) -> User:
    return make_user(db_session)


def finish(runs: BackgroundRuns, run_id: uuid.UUID) -> None:
    runs.futures[run_id].result(timeout=WAIT)


def test_a_background_run_shows_its_progress_then_finishes(
    db_session: Session, runs: BackgroundRuns, user: User
) -> None:
    fake = PausingWorkflow()
    run_id = runs.start(user_id=user.id, workflow=fake.workflow(), language="fr")
    try:
        assert fake.reached.wait(WAIT)

        # Paused in the second step: the run is running, and the first step is saved.
        during = run_log.get_run(db_session, user, run_id)
        assert during.status == "running"
        assert during.workflow == "test_workflow"
        assert during.language == "fr"
        assert [(e.recipient, e.status) for e in during.timeline] == [
            ("opportunity", "pending"),
            ("opportunity", "running"),
            ("opportunity", "succeeded"),
        ]
    finally:
        fake.release.set()
    finish(runs, run_id)

    db_session.expire_all()
    after = run_log.get_run(db_session, user, run_id)
    assert after.status == "succeeded"
    assert after.finished_at is not None
    assert [e.sequence for e in after.timeline] == [1, 2, 3, 4, 5, 6]  # no step saved twice
    assert [e.recipient for e in after.timeline][3:] == ["matching"] * 3
    # The workflow got the saved run's id, so the messages point to it.
    assert fake.contexts[0].run_id == run_id
    assert fake.contexts[0].user_id == user.id


def test_a_second_run_is_refused_while_one_is_active(
    db_session: Session, runs: BackgroundRuns, user: User
) -> None:
    other = make_user(db_session)
    fake, other_fake = PausingWorkflow(), PausingWorkflow()
    first = runs.start(user_id=user.id, workflow=fake.workflow(), language="en")
    try:
        assert fake.reached.wait(WAIT)
        with pytest.raises(RunAlreadyActiveError):
            runs.start(user_id=user.id, workflow=PausingWorkflow().workflow(), language="en")
        # Another user isn't blocked. (Its run pauses too: the test connection is shared,
        # so only one worker may use it at a time.)
        other_run = runs.start(user_id=other.id, workflow=other_fake.workflow(), language="en")
        assert other_fake.reached.wait(WAIT)
    finally:
        fake.release.set()
    finish(runs, first)
    other_fake.release.set()
    finish(runs, other_run)

    # Once it has ended, the user can start a new one.
    again = PausingWorkflow()
    again.release.set()
    finish(runs, runs.start(user_id=user.id, workflow=again.workflow(), language="en"))


def test_the_database_allows_only_one_running_run_per_user(db_session: Session, user: User) -> None:
    run_log.start_run(
        db_session, user_id=user.id, workflow="w", system="multi_agent", language="en"
    )
    # Evaluation runs (no user) aren't limited.
    for _ in range(2):
        run_log.start_run(
            db_session, user_id=None, workflow="w", system="multi_agent", language="en"
        )
    with pytest.raises(IntegrityError), db_session.begin_nested():
        run_log.start_run(
            db_session, user_id=user.id, workflow="w", system="multi_agent", language="en"
        )


def test_a_workflow_that_crashes_ends_failed_and_keeps_its_steps(
    db_session: Session, runs: BackgroundRuns, user: User
) -> None:
    fake = PausingWorkflow(crash=True)
    fake.release.set()
    run_id = runs.start(user_id=user.id, workflow=fake.workflow(), language="en")
    finish(runs, run_id)

    db_session.expire_all()
    view = run_log.get_run(db_session, user, run_id)
    assert view.status == "failed"
    assert view.stop_reason == "run_crashed"
    assert view.error is not None and view.error.code == "run_crashed"
    assert len(view.timeline) == 6  # both steps were saved as they ended


def test_runs_left_running_by_a_restart_end_failed(
    db_session: Session, session_factory: Callable[[], Session], user: User
) -> None:
    cut_off = run_log.start_run(
        db_session, user_id=user.id, workflow="w", system="multi_agent", language="en"
    )
    evaluation = run_log.start_run(
        db_session, user_id=None, workflow="w", system="multi_agent", language="en"
    )
    done = run_log.start_run(db_session, user_id=None, workflow="w", system="rules", language="en")
    run_log.fail_run(db_session, done, "step_failed")
    db_session.commit()

    assert end_interrupted_runs(session_factory) == 2

    db_session.expire_all()
    for run in (cut_off, evaluation):
        saved = db_session.get(AgentRun, run.id)
        assert saved is not None
        assert (saved.status, saved.stop_reason) == ("failed", "interrupted")
        assert saved.error == {"code": "run_interrupted"}
        assert saved.finished_at is not None
    finished = db_session.get(AgentRun, done.id)
    assert finished is not None and finished.stop_reason == "step_failed"  # untouched


@pytest.mark.parametrize("crash", [False, True])
def test_an_account_deleted_during_the_run_ends_quietly(
    db_session: Session, session_factory: Callable[[], Session], user: User, crash: bool
) -> None:
    """Audit fix: recording the end of a run whose row went with the account (CASCADE)
    used to raise in the worker. The worker and the workflow share one session here: on
    the test's shared connection, separate sessions' savepoints would undo the delete."""
    shared = session_factory()

    class NotClosing:
        def __enter__(self) -> Session:
            return shared

        def __exit__(self, *exc: object) -> None:
            pass

    def delete_then_end(ctx: WorkflowContext) -> PlanResult:
        shared.execute(delete(User).where(User.id == ctx.user_id))
        shared.commit()
        if crash:
            raise RuntimeError("bug after the account went")
        return run_plan(Plan(steps=()), context={}, language="en", runners={})

    executor = ThreadPoolExecutor(max_workers=1)
    runs = BackgroundRuns(lambda: NotClosing(), executor)  # type: ignore[arg-type, return-value]
    run_id = runs.start(
        user_id=user.id,
        workflow=Workflow(name="test_workflow", system="multi_agent", run=delete_then_end),
        language="en",
    )
    runs.futures[run_id].result(timeout=WAIT)  # raises if the worker crashed
    executor.shutdown(wait=True)
    assert shared.get(AgentRun, run_id) is None


def test_finished_runs_are_forgotten_when_the_next_one_starts(
    db_session: Session, runs: BackgroundRuns, user: User
) -> None:
    def quick(ctx: WorkflowContext) -> PlanResult:
        return run_plan(Plan(steps=()), context={}, language="en", runners={})

    workflow = Workflow(name="test_workflow", system="multi_agent", run=quick)
    first = runs.start(user_id=user.id, workflow=workflow, language="en")
    finish(runs, first)
    second = runs.start(user_id=user.id, workflow=workflow, language="en")
    finish(runs, second)
    assert list(runs.futures) == [second]
