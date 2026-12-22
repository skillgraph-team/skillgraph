"""One short code for the content of a user's sources (T-448): the same code means the
agents would read the same thing again. "Build profile" saves it with its run's result, and
the weekly re-sync (app/services/resync.py) starts no agent run while it hasn't changed.

Self-tests and confirmations are left out: no agent ever judges them (D-040).
"""

import hashlib
import json
from collections.abc import Iterable

from app.db.models import Source
from app.services.skill_profile import RULES_ONLY_SOURCES


def sources_fingerprint(sources: Iterable[Source]) -> str:
    content = sorted(
        json.dumps([str(s.id), s.kind, s.title, s.text, s.details], sort_keys=True)
        for s in sources
        if s.kind not in RULES_ONLY_SOURCES
    )
    return hashlib.sha256("\n".join(content).encode()).hexdigest()
