"""The password is kept only until the first token is stored.

Covers the token store that drops it, the options listener that must not
reload for that change, and the setup check that asks for credentials
again when there is neither a token nor a password.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed

import custom_components.loxone as loxone_init
from custom_components.loxone import _reload_on_options_change, async_setup_entry
from custom_components.loxone.coordinator import _ConfigEntryTokenStore


class _ConfigEntries:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.reloads: list[str] = []

    def async_update_entry(self, entry, **changes) -> None:
        self.calls.append(changes)
        for key, value in changes.items():
            setattr(entry, key, value)

    def async_schedule_reload(self, entry_id: str) -> None:
        self.reloads.append(entry_id)


def _entry(options: dict, data: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        entry_id="entry-1",
        title="PyLoxone",
        options=dict(options),
        data=dict(data or {}),
    )


def _options() -> dict:
    return {
        "host": "192.0.2.1",
        "port": 80,
        "username": "admin",
        "password": "secret",
    }


TOKEN = {"token": "t", "valid_until": 1, "hash_alg": "SHA256"}


def test_token_save_drops_password_in_the_same_update() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = _entry(_options())

    _ConfigEntryTokenStore(hass, entry).save(TOKEN)

    assert len(config_entries.calls) == 1
    assert "password" not in entry.options
    assert entry.options["username"] == "admin"
    assert entry.data["token"] == "t"


def test_token_reset_keeps_options_untouched() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = _entry(_options(), data=TOKEN)

    _ConfigEntryTokenStore(hass, entry).save(None)

    assert entry.options["password"] == "secret"
    assert entry.data["token"] == ""


def test_dropping_password_does_not_reload_the_entry() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = _entry(_options())
    listener = _reload_on_options_change(entry)

    _ConfigEntryTokenStore(hass, entry).save(TOKEN)
    asyncio.run(listener(hass, entry))

    assert config_entries.reloads == []


def test_changing_host_still_reloads_the_entry() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = _entry(_options())
    listener = _reload_on_options_change(entry)

    entry.options["host"] = "192.0.2.2"
    asyncio.run(listener(hass, entry))

    assert config_entries.reloads == ["entry-1"]


def test_setup_without_token_and_password_requests_reauth(monkeypatch) -> None:
    class _Unexpected(Exception):
        pass

    def _coordinator(hass, entry):
        raise _Unexpected

    monkeypatch.setattr(loxone_init, "LoxoneCoordinator", _coordinator)
    hass = SimpleNamespace(data={}, config_entries=_ConfigEntries())
    entry = _entry({**_options(), "password": ""}, data={"token": ""})

    with pytest.raises(ConfigEntryAuthFailed):
        asyncio.run(async_setup_entry(hass, entry))


def test_setup_with_token_and_no_password_continues(monkeypatch) -> None:
    class _Reached(Exception):
        pass

    def _coordinator(hass, entry):
        raise _Reached

    monkeypatch.setattr(loxone_init, "LoxoneCoordinator", _coordinator)
    hass = SimpleNamespace(data={}, config_entries=_ConfigEntries())
    entry = _entry({**_options(), "password": ""}, data=TOKEN)

    with pytest.raises(_Reached):
        asyncio.run(async_setup_entry(hass, entry))



def test_load_keeps_pin_when_token_is_empty() -> None:
    # After a reset the library still needs the stored public key pin.
    hass = SimpleNamespace(config_entries=_ConfigEntries())
    entry = _entry(
        _options(),
        data={"token": "", "public_key_pin": "sha256:" + "ab" * 32},
    )

    loaded = _ConfigEntryTokenStore(hass, entry).load()

    assert loaded is not None
    assert loaded["public_key_pin"] == "sha256:" + "ab" * 32


def test_library_ignores_token_stored_before_binding() -> None:
    # The premise of the 4 -> 5 migration: a token without the ``binding``
    # written by this version is unusable, so the password must be kept.
    import time

    from pyloxone_api.token_store import make_binding, token_from_store

    # Not expired, so only the missing binding can make the token unusable.
    data = {"token": "t", "valid_until": time.time() + 86400, "hash_alg": "SHA256"}
    binding = make_binding("192.0.2.1", 80, "admin")

    assert token_from_store(data, binding) is None
    assert token_from_store({**data, "binding": binding}, binding) is not None
