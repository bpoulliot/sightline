"""The status page says where each setting comes from (roadmap item 71).

On the pilot instance, sign-in on, the table read *not configured* for the Canvas base URL and
token while a run was reading Canvas: both had been saved in the app, and the table read the
environment alone. Each row now names the source the app actually uses — the environment, the
Settings screen, or (sign-in on) the reader's own token — and still never a value.

No Canvas and no model host is contacted: values are saved straight into the stores, and every
value is fake (``canvas.example.edu``, a documentation address, assembled tokens).
"""

from __future__ import annotations

import re
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr

from sightline.app import create_app
from sightline.config import (
    CANNOT_BE_READ,
    FROM_ENVIRONMENT,
    NOT_CONFIGURED,
    SAVED_IN_SETTINGS,
    YOURS_NOT_SAVED,
    YOURS_SAVED,
    Settings,
)
from sightline.credentials import CredentialStore
from sightline.preferences import PreferenceStore
from test_per_user import ALICE, BOB, TOKENS, as_person, signin_settings

BASE_URL = "https://canvas.example.edu"
MODEL_HOST = "http://192.0.2.10:11434"


def rows_of(html: str) -> dict[str, str]:
    """Setting name to its state, read from the rendered configuration table."""
    table = html.split('id="h-config"', 1)[1].split("</table>", 1)[0]
    found = re.findall(
        r'<th scope="row">([^<]+)</th>.*?<span class="state (state-\w+)">([^<]+)</span>',
        table,
        flags=re.S,
    )
    return {name: f"{state} {css}" for name, css, state in found}


def assert_no_values(html: str) -> None:
    assert "canvas.example.edu" not in html
    assert "192.0.2.10" not in html
    for token in TOKENS.values():
        assert token not in html


def test_settings_saved_in_the_app_read_as_saved_not_as_unconfigured(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        credentials: CredentialStore = client.app.state.credentials  # type: ignore[attr-defined]
        preferences: PreferenceStore = client.app.state.preferences  # type: ignore[attr-defined]
        credentials.save_canvas(base_url=BASE_URL, token=TOKENS[ALICE])
        preferences.set_model_host(MODEL_HOST)
        preferences.set_review_model("fake-model:1b")
        html = client.get("/").text
    rows = rows_of(html)
    assert rows["Canvas base URL"] == f"{SAVED_IN_SETTINGS} state-on"
    assert rows["Canvas API token"] == f"{SAVED_IN_SETTINGS} state-on"
    assert rows["Ollama endpoint"] == f"{SAVED_IN_SETTINGS} state-on"
    assert rows["Review model"] == f"{SAVED_IN_SETTINGS} state-on"
    assert_no_values(html)
    assert "fake-model" not in html


def test_the_environment_still_reads_as_the_environment(settings: Settings) -> None:
    from_env = settings.model_copy(
        update={"canvas_base_url": BASE_URL, "ollama_base_url": MODEL_HOST}
    )
    with TestClient(create_app(from_env)) as client:
        html = client.get("/").text
    rows = rows_of(html)
    assert rows["Canvas base URL"] == f"{FROM_ENVIRONMENT} state-on"
    assert rows["Canvas API token"] == f"{NOT_CONFIGURED} state-off"
    assert rows["Ollama endpoint"] == f"{FROM_ENVIRONMENT} state-on"
    assert rows["Review model"] == f"{NOT_CONFIGURED} state-off"
    assert_no_values(html)


def test_with_signin_the_token_row_is_the_readers_own(data_root: Path) -> None:
    with TestClient(create_app(signin_settings(data_root))) as client:
        credentials: CredentialStore = client.app.state.credentials  # type: ignore[attr-defined]
        credentials.save_canvas(base_url=BASE_URL)
        credentials.save_user_token(ALICE, TOKENS[ALICE])
        alice = client.get("/", headers=as_person(ALICE)).text
        bob = client.get("/", headers=as_person(BOB)).text
    for html in (alice, bob):
        assert rows_of(html)["Canvas base URL"] == f"{SAVED_IN_SETTINGS} state-on"
        assert "this row is yours" in html
        assert_no_values(html)
    assert rows_of(alice)["Canvas API token"] == f"{YOURS_SAVED} state-on"
    # Bob learns nothing about Alice's token, only that he has none.
    assert rows_of(bob)["Canvas API token"] == f"{YOURS_NOT_SAVED} state-off"


def test_a_credential_the_key_cannot_read_says_so_and_the_page_still_renders(
    settings: Settings,
) -> None:
    first = settings.model_copy(update={"secret_key": SecretStr(Fernet.generate_key().decode())})
    with TestClient(create_app(first)) as client:
        client.app.state.credentials.save_canvas(  # type: ignore[attr-defined]
            base_url=BASE_URL, token=TOKENS[ALICE]
        )
    rotated = settings.model_copy(update={"secret_key": SecretStr(Fernet.generate_key().decode())})
    with TestClient(create_app(rotated)) as client:
        response = client.get("/")
    assert response.status_code == 200
    rows = rows_of(response.text)
    assert rows["Canvas base URL"] == f"{CANNOT_BE_READ} state-off"
    assert rows["Canvas API token"] == f"{CANNOT_BE_READ} state-off"
    assert_no_values(response.text)
