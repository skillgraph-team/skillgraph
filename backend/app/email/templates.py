"""Email texts in en / fr / ar (M13.9), from `templates.json`, filled with `str.format`
(`{link}`, `{minutes}`, `{hours}`; the digest, M13.10: `{items}`, `{unsubscribe}`).

Emails are the one place the backend writes sentences for people: they leave the app,
so the interface can't translate them. The user's `preferred_language` picks the
version. Keep the three in step, like the locale files.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

from app.db.values import EmailKind, Language

FILE = Path(__file__).with_name("templates.json")


@cache
def _templates() -> dict[str, dict[str, dict[str, str]]]:
    data: dict[str, dict[str, dict[str, str]]] = json.loads(FILE.read_text(encoding="utf-8"))
    return data


def render(purpose: EmailKind, language: Language, **values: Any) -> tuple[str, str]:
    """(subject, text) in `language`, English if a version were missing."""
    versions = _templates()[purpose]
    chosen = versions.get(language) or versions["en"]
    return chosen["subject"], chosen["text"].format(**values)
