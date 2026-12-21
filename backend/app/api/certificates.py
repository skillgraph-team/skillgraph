"""Certificate uploads (M12.2, D-033, D-043). The service: app/services/certificate_uploads.py.

POST /sources/certificate  multipart: `file` (PDF, PNG or JPEG), and optionally
                           `education_id` or `experience_id` (the typed entry it backs)
  → 201 the certificate source; its fields are in `details` (title, issuer, issued_on,
    credential_url, credential_id, link_status)
  413 file_too_large · 415 unsupported_file_type · 422 file_unreadable / no_text_found /
  image_too_large / too_many_pages / one_entry_link · 404 not_found (entry) ·
  503 ocr_unavailable (Tesseract isn't installed on this server)
PUT  /sources/{id}/certificate-link {"education_id": ..., "experience_id": ...}
  → 200 the source; both null removes the link. 404 not_found · 422 one_entry_link
POST /sources/{id}/certificate-check  (M12.3, D-045) open the credential link on the
  issuer's site and compare it with the profile's name and the certificate's title
  → 200 the source, with `details.link_status` (checked / mismatch / unchecked / none) and
    `details.link_check` {"reason", "issuer", "checked_at"}. 404 not_found.
    Never an error for the site itself: a site that fails leaves it `unchecked`.
"""

import uuid
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict

from app.api.current_user import CurrentUser
from app.api.sources import SourceOut
from app.config import Settings, get_settings
from app.db.session import DbSession
from app.ingestion.certificate_file import OcrUnavailableError
from app.ingestion.cv_text import CvFileError, UnsupportedFileTypeError
from app.ingestion.safe_fetch import TIMEOUT_SECONDS, SafeFetcher
from app.services import certificate_link_check, certificate_uploads, usage
from app.services.cv_uploads import discard_file

router = APIRouter(prefix="/sources", tags=["sources"])


class CertificateLinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    education_id: uuid.UUID | None = None
    experience_id: uuid.UUID | None = None


def get_credential_fetcher() -> Iterator[SafeFetcher]:
    """One fetcher per request. Tests replace this with one on saved pages."""
    with httpx.Client(timeout=TIMEOUT_SECONDS, trust_env=False) as client:
        yield SafeFetcher(client)


def _error(status_code: int, code: str) -> HTTPException:
    return HTTPException(status_code, detail={"code": code})


def _one_link(education_id: uuid.UUID | None, experience_id: uuid.UUID | None) -> None:
    if education_id is not None and experience_id is not None:
        raise _error(status.HTTP_422_UNPROCESSABLE_CONTENT, "one_entry_link")


@router.post("/certificate", status_code=status.HTTP_201_CREATED)
def upload_certificate(
    file: UploadFile,
    user: CurrentUser,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    education_id: Annotated[uuid.UUID | None, Form()] = None,
    experience_id: Annotated[uuid.UUID | None, Form()] = None,
) -> SourceOut:
    _one_link(education_id, experience_id)
    data = file.file.read(settings.cv_max_bytes + 1)
    if len(data) > settings.cv_max_bytes:
        raise _error(status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large")
    try:
        source = certificate_uploads.upload_certificate(
            session,
            user,
            filename=file.filename,
            data=data,
            upload_dir=settings.upload_dir,
            education_id=education_id,
            experience_id=experience_id,
        )
    except UnsupportedFileTypeError as error:
        raise _error(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, error.code) from None
    except OcrUnavailableError as error:
        raise _error(status.HTTP_503_SERVICE_UNAVAILABLE, error.code) from None
    except CvFileError as error:
        raise _error(status.HTTP_422_UNPROCESSABLE_CONTENT, error.code) from None
    except certificate_uploads.EntryNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error.code) from None
    try:
        usage.count(session, "source_added")
        session.commit()
    except Exception:
        discard_file(settings.upload_dir, source)
        raise
    return SourceOut.model_validate(source)


@router.put("/{source_id}/certificate-link")
def link_certificate(
    source_id: uuid.UUID, body: CertificateLinkIn, user: CurrentUser, session: DbSession
) -> SourceOut:
    _one_link(body.education_id, body.experience_id)
    try:
        source = certificate_uploads.link_certificate(
            session,
            user,
            source_id,
            education_id=body.education_id,
            experience_id=body.experience_id,
        )
    except (
        certificate_uploads.CertificateNotFoundError,
        certificate_uploads.EntryNotFoundError,
    ) as error:
        raise _error(status.HTTP_404_NOT_FOUND, error.code) from None
    session.commit()
    return SourceOut.model_validate(source)


@router.post("/{source_id}/certificate-check")
def check_certificate_link(
    source_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    fetcher: Annotated[SafeFetcher, Depends(get_credential_fetcher)],
) -> SourceOut:
    try:
        source = certificate_link_check.check_certificate_link(
            session, user, source_id, fetcher=fetcher
        )
    except certificate_uploads.CertificateNotFoundError as error:
        raise _error(status.HTTP_404_NOT_FOUND, error.code) from None
    session.commit()
    return SourceOut.model_validate(source)
