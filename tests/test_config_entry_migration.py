"""Tests for Loxone config entry migrations."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.loxone import async_migrate_entry
from custom_components.loxone.const import (
    CONF_AUTO_OPENING_CONTACTS,
    CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN,
    CONF_SCENE_GEN_DELAY,
    CONF_VERIFY_SSL,
    DEFAULT_DELAY_SCENE,
    DEFAULT_VERIFY_SSL,
    OPENING_CONTACTS_MINOR_VERSION,
)


class _ConfigEntries:
    def __init__(self) -> None:
        self.calls = []

    def async_update_entry(self, entry, **changes) -> None:
        self.calls.append(changes)
        for key, value in changes.items():
            setattr(entry, key, value)


def test_version_three_migration_uses_home_assistant_update_api() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(version=3, minor_version=1, options={"host": "192.0.2.1"}, data={})

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.version == 5
    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert entry.options[CONF_VERIFY_SSL] is DEFAULT_VERIFY_SSL
    assert len(config_entries.calls) == 1


def test_version_one_migrates_through_all_versions_in_one_update() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(version=1, minor_version=1, options={}, data={})

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.version == 5
    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert entry.options[CONF_LIGHTCONTROLLER_SUBCONTROLS_GEN] is True
    assert entry.options[CONF_SCENE_GEN_DELAY] == DEFAULT_DELAY_SCENE
    assert entry.options[CONF_AUTO_OPENING_CONTACTS] is False
    assert entry.options[CONF_VERIFY_SSL] is DEFAULT_VERIFY_SSL
    assert len(config_entries.calls) == 1


def test_version_four_with_token_drops_stored_password() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(
        version=4,
        minor_version=1,
        options={"host": "192.0.2.1", "username": "admin", "password": "secret"},
        data={
            "token": "t",
            "valid_until": 1,
            "hash_alg": "SHA256",
            "binding": {"url": "192.0.2.1", "port": 80, "user": "admin"},
        },
    )

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.version == 5
    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert "password" not in entry.options
    assert entry.options["username"] == "admin"


def test_version_four_with_unbound_token_keeps_password() -> None:
    # Tokens stored before 0.12 have no binding. The library ignores them,
    # so the password must stay for the login that follows.
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(
        version=4,
        minor_version=1,
        options={"host": "192.0.2.1", "username": "admin", "password": "secret"},
        data={"token": "t", "valid_until": 1, "hash_alg": "SHA256"},
    )

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.version == 5
    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert entry.options["password"] == "secret"


def test_version_four_without_token_keeps_password_until_first_login() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(
        version=4,
        minor_version=1,
        options={"host": "192.0.2.1", "password": "secret"},
        data={"token": ""},
    )

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.version == 5
    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert entry.options["password"] == "secret"


def test_opening_contact_migration_preserves_an_explicit_option() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(
        version=5, minor_version=1, options={CONF_AUTO_OPENING_CONTACTS: True}, data={}
    )

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert entry.minor_version == OPENING_CONTACTS_MINOR_VERSION
    assert entry.options[CONF_AUTO_OPENING_CONTACTS] is True


def test_current_version_does_not_update_entry() -> None:
    config_entries = _ConfigEntries()
    hass = SimpleNamespace(config_entries=config_entries)
    entry = SimpleNamespace(
        version=5, minor_version=OPENING_CONTACTS_MINOR_VERSION,
        options={CONF_AUTO_OPENING_CONTACTS: True}, data={},
    )

    assert asyncio.run(async_migrate_entry(hass, entry)) is True

    assert config_entries.calls == []
