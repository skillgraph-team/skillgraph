"""The weekly re-sync switch (M12.6, D-044): on by default, the user can turn it off.
Needs the test database."""

from fastapi.testclient import TestClient

from tests.api.test_profile import log_in, sign_up

EMAIL = "resync-student@example.com"


def test_on_by_default_and_can_be_turned_off(client: TestClient) -> None:
    sign_up(client, EMAIL)
    log_in(client, EMAIL)
    assert client.get("/profile/resync").json() == {"enabled": True}
    assert client.put("/profile/resync", json={"enabled": False}).json() == {"enabled": False}
    assert client.get("/profile/resync").json() == {"enabled": False}


def test_needs_a_login(client: TestClient) -> None:
    assert client.get("/profile/resync").status_code == 401
