"""Writes the demo personas' CVs as Word files (M10.3): docs/demo/cvs/*.docx.

    cd backend && uv run python ../scripts/demo_cvs.py

Each CV is the text of a made-up evaluation test profile (backend/eval/data/profiles/),
so the demo shows outcomes the evaluation has already measured, and no real person's
data is involved. Run it again after a test profile's text changes. Uses python-docx,
which the backend already has, so run it with the backend's environment.
"""

import json
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "backend" / "eval" / "data" / "profiles"
OUT = ROOT / "docs" / "demo" / "cvs"

# persona letter -> (test profile, file name); docs/demo/script.md says who is who.
PERSONAS = {
    "A": ("p07", "persona-a-devops-en.docx"),
    "B": ("p12", "persona-b-web-php-fr.docx"),
    "C": ("p08", "persona-c-mobile-en.docx"),
}


def write_cv(profile_id: str, path: Path) -> None:
    profile = json.loads((PROFILES / f"{profile_id}.json").read_text(encoding="utf-8"))
    document = Document()
    lines = profile["cv_text"].splitlines()
    document.add_heading(lines[0], level=1)
    for line in lines[1:]:
        document.add_paragraph(line)
    document.save(str(path))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for letter, (profile_id, name) in PERSONAS.items():
        write_cv(profile_id, OUT / name)
        print(f"persona {letter}: {profile_id} -> docs/demo/cvs/{name}")


if __name__ == "__main__":
    main()
