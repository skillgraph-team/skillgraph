"""One short code for the content of a user's sources (T-448): the same code means the
agents would read the same thing again. "Build profile" saves it with its run's result, and
the weekly re-sync (app/services/resync.py) starts no agent run while it hasn't changed.

Self-tests and confirmations are left out: no agent ever judges them (D-040). So is the
mark a build leaves on the repos it read (app/services/repo_reading.py): it isn't content.
"""

import hashlib
import json
from collections.abc import Iterable
from typing import Any

from app.db.models import Source

RULES_ONLY_SOURCES = ("self_test", "confirmation")
"""Sources whose evidence no agent ever judges (D-040): self-tests and confirmations."""

READ_MARK = "read_by_build"
"""Key in a repo source's `details`: the last profile build read it as it is now."""


def sources_fingerprint(sources: Iterable[Source]) -> str:
    content = sorted(
        json.dumps([str(s.id), s.kind, s.title, s.text, _content(s)], sort_keys=True)
        for s in sources
        if s.kind not in RULES_ONLY_SOURCES
    )
    return hashlib.sha256("\n".join(content).encode()).hexdigest()


def _content(source: Source) -> dict[str, Any]:
    return {k: v for k, v in (source.details or {}).items() if k != READ_MARK}
