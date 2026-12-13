"""Writes the backend's API description to docs/openapi.json (M2.6), so the endpoints,
their inputs and outputs can be read without running the app.

    cd backend && uv run python ../scripts/export_openapi.py

Run it after changing an endpoint and commit the file. The frontend's types in
frontend/src/api/*.ts are written by hand from it (no generator: one less dependency).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402

out = ROOT / "docs" / "openapi.json"
out.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out.relative_to(ROOT)}: {len(app.openapi()['paths'])} paths")
