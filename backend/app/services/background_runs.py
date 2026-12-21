"""Background runs (M5.7, D-035): start a workflow in a worker thread, save its progress
step by step, and allow at most one running run per user.

    runs = BackgroundRuns(SessionLocal, ThreadPoolExecutor(max_workers=4))
    run_id = runs.start(user_id=user.id, workflow=WORKFLOWS["build_profile"], language="fr")
    # ... GET /runs/{run_id} shows the status and the steps done so far

How it works, step by step:
1. `start` opens its own session, refuses if the user already has a `running` run
   (`RunAlreadyActiveError`), and saves a new `running` run (`run_log.start_run`). The
   database also refuses a second running run (a partial unique index), so two requests
   at the same moment can't both start one. Committed at once, so the id can be read.
2. The work goes to the thread pool; `start` returns the run id straight away.
3. In the worker thread, with a new session: the workflow runs (`Workflow.run`). After
   each step, the orchestrator calls `on_step`, which saves that step's messages and the
   counters (`run_log.record_step`) and commits, so the progress can be read.
4. At the end, `run_log.finish_run` saves how it ended. If the workflow raised (a bug,
   outside any step), the error is logged with its traceback and the run is ended
   `failed` with `run_crashed`. Either way the run never stays `running`.
5. A server restart kills the threads: at startup, `mark_interrupted` ends any run still
   `running` as `failed` / `interrupted` (see app/main.py).

Sessions are not shared between threads: the request, `start` and each worker use their
own (`session_factory`).
"""

import logging
import uuid
from collections.abc import Callable
from concurrent.futures import Executor, Future
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.runtime.orchestrator import PlanResult, RunUsage, StepOutcome
from app.db.models import AgentRun
from app.db.values import Language, System
from app.services import run_log

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]


class RunAlreadyActiveError(Exception):
    """The user already has a run in progress."""

    code = "run_already_active"


@dataclass(frozen=True)
class WorkflowContext:
    """What a workflow gets: who it's for, the language to write in, the saved run's id
    (pass it to `run_plan(run_id=...)`) and progress hook (`run_plan(on_step=...)`), and
    a way to open its own database sessions (to read its inputs and, through a service,
    save what it produced; M6.4)."""

    user_id: uuid.UUID
    language: Language
    run_id: uuid.UUID
    on_step: Callable[[StepOutcome, RunUsage], None]
    session_factory: SessionFactory


@dataclass(frozen=True)
class Workflow:
    """A named job that runs a plan (e.g. `build_profile`, M6.4). `run` builds its own
    agents, read-only session and budget, and returns the plan result."""

    name: str
    system: System
    run: Callable[[WorkflowContext], PlanResult]


class BackgroundRuns:
    def __init__(self, session_factory: SessionFactory, executor: Executor) -> None:
        self._session_factory = session_factory
        self._executor = executor
        self.futures: dict[uuid.UUID, Future[None]] = {}
        """The work of each run started here (tests wait on these)."""

    def start(self, *, user_id: uuid.UUID, workflow: Workflow, language: Language) -> uuid.UUID:
        with self._session_factory() as session:
            if run_log.has_running_run(session, user_id):
                raise RunAlreadyActiveError
            try:
                run = run_log.start_run(
                    session,
                    user_id=user_id,
                    workflow=workflow.name,
                    system=workflow.system,
                    language=language,
                )
                session.commit()
            except IntegrityError:  # another request started one a moment ago
                session.rollback()
                raise RunAlreadyActiveError from None
            run_id = run.id
        # Forget runs that are over, so a long-running server doesn't keep them all.
        self.futures = {k: f for k, f in self.futures.items() if not f.done()}
        self.futures[run_id] = self._executor.submit(
            self._execute, run_id, user_id, workflow, language
        )
        return run_id

    def _execute(
        self, run_id: uuid.UUID, user_id: uuid.UUID, workflow: Workflow, language: Language
    ) -> None:
        with self._session_factory() as session:
            run = session.get(AgentRun, run_id)
            if run is None:  # deleted in the meantime (e.g. the account): nothing to do
                return

            def on_step(outcome: StepOutcome, usage: RunUsage) -> None:
                run_log.record_step(session, run, outcome, usage)
                session.commit()

            try:
                result = workflow.run(
                    WorkflowContext(
                        user_id=user_id,
                        language=language,
                        run_id=run_id,
                        on_step=on_step,
                        session_factory=self._session_factory,
                    )
                )
            except Exception:
                logger.exception("run %s (workflow %s) crashed", run_id, workflow.name)
                session.rollback()
                # The rollback expired `run`; it may be gone (the account was deleted).
                if (ended := session.get(AgentRun, run_id)) is None:
                    return
                run_log.fail_run(session, ended, "run_crashed")
            else:
                session.expire_all()
                if (ended := session.get(AgentRun, run_id)) is None:
                    return  # deleted while it ran (e.g. the account): nothing to record
                run_log.finish_run(session, ended, result)
            session.commit()


def end_interrupted_runs(session_factory: SessionFactory) -> int:
    """At server start (app/main.py): end the runs a restart cut off. Returns how many."""
    with session_factory() as session:
        count = run_log.mark_interrupted(session)
        session.commit()
    if count:
        logger.warning("%d run(s) were interrupted by a restart and marked failed", count)
    return count
