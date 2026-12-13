"""Reading a certificate file (M12.2): PDF, PNG or JPEG, to plain text.

    read = read_certificate(data)   # CertificateFile(file_type="png", text="…")

- **PDF:** its text layer, with the CV reader's limits and errors (app/ingestion/cv_text.py).
  A PDF with no text (a scan) raises `NoTextFoundError`: the screen suggests uploading a
  photo of it instead.
- **PNG / JPEG:** read with Tesseract OCR (Rasen's choice, #96), English and French
  (`OCR_LANGUAGES`). The image is refused before decoding if it has more than `MAX_PIXELS`
  (a "decompression bomb" guard), and OCR stops after `OCR_TIMEOUT_SECONDS`.
- Anything else: `UnsupportedFileTypeError`.

Tesseract is a separate program: found on the PATH, else in its usual Windows folder
(`tesseract_command`). Missing: `OcrUnavailableError`. Its language files come from its
own folder or `TESSDATA_PREFIX`.
"""

import io
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pytesseract
from PIL import Image, UnidentifiedImageError

from app.ingestion.cv_text import (
    CvFileError,
    NoTextFoundError,
    UnreadableFileError,
    UnsupportedFileTypeError,
    _read_pdf,
    clean_text,
)

CertificateType = Literal["pdf", "png", "jpeg"]
MAX_PIXELS = 40_000_000
OCR_LANGUAGES = "eng+fra"
OCR_TIMEOUT_SECONDS = 60
WINDOWS_TESSERACT = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")


class ImageTooLargeError(CvFileError):
    code = "image_too_large"


class OcrUnavailableError(CvFileError):
    """Tesseract isn't installed on this server."""

    code = "ocr_unavailable"


@dataclass(frozen=True)
class CertificateFile:
    file_type: CertificateType
    text: str


def tesseract_command() -> str | None:
    found = shutil.which("tesseract")
    if found:
        return found
    return str(WINDOWS_TESSERACT) if WINDOWS_TESSERACT.exists() else None


def file_type_of(data: bytes) -> CertificateType:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    raise UnsupportedFileTypeError


def _read_image(data: bytes) -> str:
    try:
        with Image.open(io.BytesIO(data)) as image:  # reads the header only, not the pixels
            if image.width * image.height > MAX_PIXELS:
                raise ImageTooLargeError
            image.load()
            picture = image.convert("L")
    except CvFileError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise UnreadableFileError from error
    command = tesseract_command()
    if command is None:
        raise OcrUnavailableError
    pytesseract.pytesseract.tesseract_cmd = command
    try:
        return str(
            pytesseract.image_to_string(picture, lang=OCR_LANGUAGES, timeout=OCR_TIMEOUT_SECONDS)
        )
    except RuntimeError as error:  # pytesseract's timeout
        raise UnreadableFileError from error
    except pytesseract.TesseractError as error:
        raise OcrUnavailableError from error


def read_certificate(data: bytes) -> CertificateFile:
    file_type = file_type_of(data)
    raw = _read_pdf(data)[0] if file_type == "pdf" else _read_image(data)
    text = clean_text(raw)
    if not text:
        raise NoTextFoundError
    return CertificateFile(file_type=file_type, text=text)
