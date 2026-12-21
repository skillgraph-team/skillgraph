"""Certificate uploads (M12.2, D-033, D-043): read the file, keep its fields, the file
itself, and optionally its link to a typed education or experience entry.

`upload_certificate` does it in this order, so a bad file leaves nothing behind:
1. read the text (app/ingestion/certificate_file.py: PDF text layer, or OCR for images);
   a bad file raises a `CvFileError` here, before anything is saved;
2. read the fields (app/ingestion/certificate_fields.py): title, issuer, date, credential
   link and id. `link_status` is `unchecked` when there is a link or id (M12.3 checks it),
   else `none`;
3. check the entry to link belongs to the user (`EntryNotFoundError`), add the `sources`
   row (kind `certificate`, fields in `details`), then write the file to
   `<upload_dir>/<user id>/<source id>.<pdf|png|jpeg>`.

`link_certificate` changes or removes the link later. For education, the certificate is
how a typed entry counts as evidence (D-033). Skills come when the profile is built
(app/services/certificate_evidence.py). Flushes but never commits.
"""

import uuid
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Education, Experience, Profile, Source, User
from app.ingestion.certificate_fields import read_fields
from app.ingestion.certificate_file import read_certificate
from app.ingestion.language import detect_language
from app.services import plans
from app.services.cv_uploads import TITLE_MAX_CHARS, file_title
from app.services.skill_profile import recompute_skills


class EntryNotFoundError(Exception):
    """No education or experience entry with this id belongs to the user."""

    code = "not_found"


class CertificateNotFoundError(Exception):
    code = "not_found"


def _check_entry(
    session: Session, user: User, education_id: uuid.UUID | None, experience_id: uuid.UUID | None
) -> None:
    if education_id is not None:
        owner = session.scalar(
            select(Profile.user_id)
            .join(Education, Education.profile_id == Profile.id)
            .where(Education.id == education_id)
        )
        if owner != user.id:
            raise EntryNotFoundError
    if experience_id is not None:
        owner = session.scalar(
            select(Profile.user_id)
            .join(Experience, Experience.profile_id == Profile.id)
            .where(Experience.id == experience_id)
        )
        if owner != user.id:
            raise EntryNotFoundError


def upload_certificate(
    session: Session,
    user: User,
    *,
    filename: str | None,
    data: bytes,
    upload_dir: Path,
    education_id: uuid.UUID | None = None,
    experience_id: uuid.UUID | None = None,
) -> Source:
    plans.check_user(session, user, "documents")  # M16.1: before reading the file
    read = read_certificate(data)
    # The student's own name is never the title (Kaggle and LinkedIn put it first).
    display_name = session.scalar(select(Profile.display_name).where(Profile.user_id == user.id))
    fields = read_fields(read.text, recipient=display_name)
    _check_entry(session, user, education_id, experience_id)
    has_link = fields.credential_url is not None or fields.credential_id is not None
    source = Source(
        user_id=user.id,
        kind="certificate",
        title=(fields.title or file_title(filename))[:TITLE_MAX_CHARS],
        language=detect_language(read.text),
        text=read.text,
        details={"file_type": read.file_type, "size_bytes": len(data)}
        | asdict(fields)
        | {"link_status": "unchecked" if has_link else "none"},
        education_id=education_id,
        linked_experience_id=experience_id,
    )
    session.add(source)
    session.flush()  # gives the source its id, used as the file name

    relative = f"{user.id}/{source.id}.{read.file_type}"
    path = upload_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        source.storage_path = relative
        session.flush()
    except Exception:
        path.unlink(missing_ok=True)  # no row points to it: don't leave it on disk
        raise
    return source


def link_certificate(
    session: Session,
    user: User,
    source_id: uuid.UUID,
    *,
    education_id: uuid.UUID | None,
    experience_id: uuid.UUID | None,
) -> Source:
    source = session.scalar(
        select(Source).where(
            Source.id == source_id, Source.user_id == user.id, Source.kind == "certificate"
        )
    )
    if source is None:
        raise CertificateNotFoundError
    _check_entry(session, user, education_id, experience_id)
    source.education_id, source.linked_experience_id = education_id, experience_id
    session.flush()
    recompute_skills(session, user, cause="new_source")
    return source
