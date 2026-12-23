"""Sources: things we read skills from (M3.5: CV upload). GitHub import: app/api/github.py.

GET    /sources       → 200 the user's sources, newest first (M3.7). A summary only: no
                        text or details, which can be large; `url` is a repo's GitHub page
                        and `repo` its facts (M18.4), null for other kinds
POST   /sources/cv    form field `file` (PDF or .docx) → 201 the new source, with its text
DELETE /sources/{id}  → 204; a CV's file is deleted too (M3.7). 404 `not_found` for an id
                        that isn't the user's

Errors (body `{"detail": {"code": ...}}`):
- 413 `file_too_large`: bigger than the CV_MAX_BYTES setting (default 5 MB)
- 415 `unsupported_file_type`: not a PDF or .docx (the bytes are checked, not the name)
- 422 `file_unreadable`: broken or password-protected file
- 422 `too_many_pages`: a PDF with more pages than a CV has
- 422 `no_text_found`: no text in it, e.g. a scanned paper CV
- 422 (FastAPI's own validation error): no `file` field sent

How the file is read and stored: app/services/cv_uploads.py.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.api.current_user import CurrentUser
from app.config import Settings, get_settings
from app.db.models import Profile, Source
from app.db.session import DbSession
from app.ingestion.cv_text import CvFileError, UnsupportedFileTypeError
from app.services import cv_uploads, usage
from app.services import sources as source_service

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    language: str | None
    text: str | None
    details: dict[str, Any]
    education_id: uuid.UUID | None = None
    linked_experience_id: uuid.UUID | None = None
    """A certificate's link to the typed entry it backs (M12.2)."""
    created_at: datetime


class AiCreditOut(BaseModel):
    """AI tools credited in the user's latest commit messages. Information only (D-048)."""

    commits_checked: int
    commits_credited: int
    tools: list[str]


class CommitsOut(BaseModel):
    by_user: int
    total: int
    """Without bots."""


class RepoFacts(BaseModel):
    """What the sources screen says about a repo. Never its files' text."""

    added_by_user: bool
    """Added by name (M18.4): it can be removed for good."""
    owned: bool
    is_fork: bool
    """A fork's code isn't read and never counts."""
    commits: CommitsOut | None
    """Null: a fork, or GitHub can't say."""
    code_files: int | None
    """Code files read. Null: imported before we read code (M18.2), import again."""
    code_files_by_user: int | None
    """Those that count as the user's (evidence model 3.2b)."""
    ai_credit: AiCreditOut | None


class SourceSummary(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    language: str | None
    url: str | None
    """A repo's GitHub page, or a portfolio's address (M12.8)."""
    link_status: str | None = None
    """A certificate's credential link check (M12.3): none / unchecked / checked / mismatch."""
    repo: RepoFacts | None = None
    created_at: datetime


def _repo_facts(details: dict[str, Any], github_username: str | None) -> RepoFacts:
    username = (github_username or "").lower()
    owned = username != "" and str(details.get("owner", "")).lower() == username
    commits, files = details.get("commits"), details.get("code_files")
    authored = [file.get("authored") for file in files or []]
    return RepoFacts(
        added_by_user=bool(details.get("added_by_user")),
        owned=owned,
        is_fork=bool(details.get("is_fork")),
        commits=CommitsOut(**commits) if commits and commits["total"] else None,
        code_files=None if files is None else len(files),
        code_files_by_user=(
            None if files is None else sum(a or (a is None and owned) for a in authored)
        ),
        ai_credit=AiCreditOut(**credit) if (credit := details.get("ai_credit")) else None,
    )


def source_summary(source: Source, github_username: str | None) -> SourceSummary:
    details = source.details or {}
    url = details.get("html_url") if source.kind == "github_repo" else details.get("url")
    status = details.get("link_status") if source.kind == "certificate" else None
    return SourceSummary(
        id=source.id,
        kind=source.kind,
        title=source.title,
        language=source.language,
        url=url if isinstance(url, str) else None,
        link_status=status if isinstance(status, str) else None,
        repo=_repo_facts(details, github_username) if source.kind == "github_repo" else None,
        created_at=source.created_at,
    )


def _error(status_code: int, code: str) -> HTTPException:
    return HTTPException(status_code, detail={"code": code})


@router.post("/cv", status_code=status.HTTP_201_CREATED)
def upload_cv(
    file: UploadFile,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SourceOut:
    # Read one byte more than allowed: if we get it, the file is too big.
    data = file.file.read(settings.cv_max_bytes + 1)
    if len(data) > settings.cv_max_bytes:
        raise _error(status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large")
    try:
        source = cv_uploads.upload_cv(
            session, user, filename=file.filename, data=data, upload_dir=settings.upload_dir
        )
    except UnsupportedFileTypeError as error:
        raise _error(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, error.code) from None
    except CvFileError as error:
        raise _error(status.HTTP_422_UNPROCESSABLE_CONTENT, error.code) from None
    try:
        usage.count(session, "source_added")
        session.commit()
    except Exception:
        cv_uploads.discard_file(settings.upload_dir, source)
        raise
    return SourceOut.model_validate(source)


@router.get("")
def list_sources(user: CurrentUser, session: DbSession) -> list[SourceSummary]:
    username = session.scalar(select(Profile.github_username).where(Profile.user_id == user.id))
    return [source_summary(s, username) for s in source_service.list_sources(session, user)]


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    try:
        delete_file = source_service.delete_source(
            session,
            user,
            source_id,
            upload_dir=settings.upload_dir,
            github_cache_dir=settings.github_cache_dir,
        )
    except source_service.SourceNotFoundError:
        raise _error(status.HTTP_404_NOT_FOUND, "not_found") from None
    session.commit()
    delete_file()
