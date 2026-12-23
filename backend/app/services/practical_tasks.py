"""Checking a practical task attempt (M11.6, D-021, D-040): the student names their GitHub
repo, and SkillGraph reads the result of the tests GitHub ran there. No code runs here.

`check_attempt(session, user, attempt_id, repo, github)`:
1. The attempt must be the user's, a practical task, and still open (an attempt past its
   7 days is closed first: not passed, or incomplete if never checked).
2. The user must have a GitHub username on their profile and have consented to reading
   GitHub (M3.9): the repo has to belong to that account.
3. `check_submission` (app/assessments/submission_check.py) reads the repo: owner,
   unchanged template files, no forbidden code, our workflow's run for the latest
   commit, started before the deadline.
4. The check is kept on the attempt (`details`: repo, last check, when). A pass finishes
   the attempt (every test passed) and becomes `self_test` evidence like a quiz
   (app/services/self_test_evidence.py). Anything else leaves it open: the student can
   fix their code and check again, as often as they like, within the 7 days.

GitHub's own errors (rate limit, unavailable) come out of the GitHub client unchanged;
the API turns them into codes. Like the other services this flushes but never commits.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessments.practical import task_for_skill
from app.assessments.submission_check import check_submission
from app.db.models import Profile, User
from app.ingestion.github_client import GitHubClient
from app.services.assessments import (
    AssessmentError,
    AssessmentUnavailableError,
    AttemptFinishedError,
    AttemptView,
    WrongFormatError,
    attempt_view,
    close_if_expired,
    own_attempt,
)
from app.services.github_consent import has_github_consent
from app.services.self_test_evidence import record_self_test


class GitHubAccountRequiredError(AssessmentError):
    """No GitHub username on the profile, or no consent to read GitHub (M3.9)."""

    code = "github_consent_required"


def check_attempt(
    session: Session,
    user: User,
    attempt_id: uuid.UUID,
    repo: str,
    github: GitHubClient,
    now: datetime | None = None,
) -> AttemptView:
    now = now or datetime.now(UTC)
    attempt, assessment = own_attempt(session, user, attempt_id)
    if assessment.format != "practical_task":
        raise WrongFormatError(attempt_id)
    if close_if_expired(attempt, now):
        session.flush()
        record_self_test(session, user.id, assessment)
        return attempt_view(session, attempt, assessment, now)
    if attempt.finished_at is not None:
        raise AttemptFinishedError(attempt_id)
    profile = session.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None or not profile.github_username or not has_github_consent(profile):
        raise GitHubAccountRequiredError(attempt_id)
    task = task_for_skill(assessment.skill_id)
    if task is None:
        raise AssessmentUnavailableError(assessment.id)

    result = check_submission(github, task, repo, profile.github_username, attempt.deadline_at)
    attempt.details = {
        "repo": repo,
        "last_check": result.model_dump(mode="json"),
        "checked_at": now.isoformat(),
    }
    if result.state == "passed":
        attempt.score = attempt.max_score
        attempt.passed = True
        attempt.incomplete = False
        attempt.finished_at = now
    session.flush()
    if result.state == "passed":
        record_self_test(session, user.id, assessment)
    return attempt_view(session, attempt, assessment, now)
