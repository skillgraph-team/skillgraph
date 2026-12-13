"""Reading a certificate file (M12.2): a PDF's text layer, or an image through Tesseract
OCR. The OCR test is skipped where Tesseract isn't installed (CI). All text is made up."""

import io
from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

from app.ingestion.certificate_file import (
    ImageTooLargeError,
    read_certificate,
    tesseract_command,
)
from app.ingestion.cv_text import NoTextFoundError, UnsupportedFileTypeError
from tests.fixtures.certificates.texts import CERT_EN

FONTS = [
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
]


def pdf(text: str) -> bytes:
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=12)
    for line in text.splitlines():
        doc.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(doc.output())


def png(text: str) -> bytes:
    font_path = next((f for f in FONTS if f.exists()), None)
    if font_path is None:
        pytest.skip("no TrueType font to draw the test image")
    font = ImageFont.truetype(str(font_path), 36)
    image = Image.new("RGB", (1400, 80 + 50 * len(text.splitlines())), "white")
    draw = ImageDraw.Draw(image)
    for n, line in enumerate(text.splitlines()):
        draw.text((40, 40 + 50 * n), line, fill="black", font=font)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def test_a_pdf_is_read_from_its_text_layer() -> None:
    read = read_certificate(pdf(CERT_EN))
    assert read.file_type == "pdf"
    assert "Python for Data Science" in read.text


@pytest.mark.skipif(tesseract_command() is None, reason="Tesseract isn't installed here")
def test_an_image_is_read_with_ocr() -> None:
    read = read_certificate(
        png("Certificate of Completion\nhas successfully completed\nIntroduction to SQL")
    )
    assert read.file_type == "png"
    assert "Introduction to SQL" in read.text


def test_an_image_with_too_many_pixels_is_refused() -> None:
    image = Image.new("1", (9000, 9000))
    out = io.BytesIO()
    image.save(out, format="PNG")
    with pytest.raises(ImageTooLargeError):
        read_certificate(out.getvalue())


def test_other_files_are_refused() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        read_certificate(b"GIF89a not a certificate")


def test_a_pdf_without_text_says_so() -> None:
    doc = FPDF()
    doc.add_page()
    with pytest.raises(NoTextFoundError):
        read_certificate(bytes(doc.output()))
