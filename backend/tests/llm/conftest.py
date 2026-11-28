"""Shared setup for the LLM tests (M2.2).

`no_network` runs for every test in this folder: opening any network connection fails
the test. That is how "tests pass with the network off" is checked: the providers are
tested with httpx's fake transport and the client with fakes or saved cassettes.
"""

import socket
from collections.abc import Iterator
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("network is off in the LLM tests")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    yield
