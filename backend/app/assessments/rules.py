"""The quiz rules of docs/design/assessments.md §2–3 (D-020), as numbers in one place.

Changing one of these changes what "assessed" means: it needs a new D-entry approved by
the contract owner, not just an edit here. Practical-task rules come with M11.6.
"""

from datetime import timedelta

QUIZ_DRAW: dict[str, int] = {"easy": 2, "medium": 2, "hard": 2}
"""How many questions of each difficulty one attempt draws, in this order on screen."""

QUIZ_QUESTION_COUNT = sum(QUIZ_DRAW.values())
QUIZ_SECONDS_PER_QUESTION = 90
QUIZ_TIME_LIMIT = timedelta(seconds=QUIZ_SECONDS_PER_QUESTION * QUIZ_QUESTION_COUNT)
QUIZ_PASS_MARK = 5
"""Correct answers needed to pass (5 of 6, ≥ 80 %)."""

QUIZ_ATTEMPTS_PER_WINDOW = 3
ATTEMPT_WINDOW = timedelta(days=30)
"""Attempts are counted over a rolling window, per assessment, by start time."""

WAIT_AFTER_NOT_PASSED = timedelta(hours=24)
"""After a result that isn't a pass (incomplete included), wait this long."""

SUBMIT_GRACE = timedelta(seconds=5)
"""A submission arriving this soon after the deadline still counts as in time: it covers
the network delay between the student pressing "submit" and the server receiving it
(T-328). The browser's timer reaches zero at the real deadline."""


# --- practical tasks (M11.6, assessments.md §2-3) --------------------------------------

TASK_WINDOW = timedelta(days=7)
"""From starting a task to the last check that counts; resubmitting within it is free."""
TASK_ATTEMPTS_PER_WINDOW = 2


def attempts_allowed(format: str) -> int:
    return TASK_ATTEMPTS_PER_WINDOW if format == "practical_task" else QUIZ_ATTEMPTS_PER_WINDOW
