"""Record / replay (M2.2): save each LLM answer to a file (a cassette) and play it back,
so tests are free, fast, repeatable and never use the network.

`CassetteProvider` wraps one real provider:
- `replay`: answer only from cassettes. No cassette: `CassetteMissingError`. Never calls
  the provider. Tests and CI always use this.
- `record`: use the cassette if there is one, otherwise call the provider and save the
  answer. To re-record one, delete its file. (`live` mode doesn't use this class at all.)

**The file name is the request.** `<provider>__<model>__<hash>.json`, where the hash
covers provider, model and the exact messages. Change a prompt or a model and it's a
new cassette. The file also holds the request itself, so a reviewer can read it.

**"Can't answer now" is recorded too**, so a replay goes down the same fallback path as
the live run did (D-034). In `record` mode such a cassette is ignored and the provider is
asked again, since a used-up quota is usually back the next day.

Cassettes from real CVs contain personal data. The default folder
(`backend/storage/llm_cassettes`) is git-ignored; only made-up test data is committed,
in `tests/fixtures/llm/cassettes`.
"""

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from app.llm.errors import CassetteMissingError, ProviderUnavailableError
from app.llm.types import ChatMessage, Provider, Reply

CassetteMode = Literal["record", "replay"]


def cassette_path(
    cassette_dir: Path, provider: str, model: str, messages: Sequence[ChatMessage]
) -> Path:
    request = _request(provider, model, messages)
    digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:16]
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "-", model)
    return cassette_dir / f"{provider}__{safe_model}__{digest}.json"


class CassetteProvider:
    def __init__(self, inner: Provider, *, mode: CassetteMode, cassette_dir: Path) -> None:
        self.inner = inner
        self.name = inner.name
        self.model = inner.model
        self._mode = mode
        self._dir = cassette_dir

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        path = cassette_path(self._dir, self.name, self.model, messages)
        saved = _load(path)
        if self._mode == "replay":
            if saved is None:
                raise CassetteMissingError(path)
            return self._play(saved)
        if saved is not None and "reply" in saved:
            return self._play(saved)

        try:
            reply = self.inner.complete(messages)
        except ProviderUnavailableError as err:
            self._save(path, messages, {"unavailable": {"reason": err.reason}})
            raise
        self._save(path, messages, {"reply": reply.model_dump(exclude={"source"})})
        return reply

    def _play(self, saved: dict[str, Any]) -> Reply:
        if "unavailable" in saved:
            raise ProviderUnavailableError(self.name, saved["unavailable"]["reason"], "recorded")
        return Reply.model_validate({**saved["reply"], "source": "cassette"})

    def _save(self, path: Path, messages: Sequence[ChatMessage], outcome: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        content = {**_request(self.name, self.model, messages), **outcome}
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _request(provider: str, model: str, messages: Sequence[ChatMessage]) -> dict[str, Any]:
    return {"provider": provider, "model": model, "messages": [m.model_dump() for m in messages]}


def _load(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data
