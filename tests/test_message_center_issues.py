"""The message center only clears its own repair issues."""

from __future__ import annotations

import json
from types import SimpleNamespace

from homeassistant.helpers import issue_registry as ir

from custom_components.loxone.const import DOMAIN, EVENT
from custom_components.loxone.issues import (
    ISSUE_HTTPS_AVAILABLE,
    ISSUE_PUBLIC_KEY_CHANGED,
    MESSAGE_CENTER_ISSUE_KEY,
    create_public_key_issue,
    issue_id,
    update_https_issues,
)

MESSAGE_CENTER = "4d536763-7474-6c63-ffff-4d536774746c6301"
ENTRY = {
    "entryUuid": "entry-1",
    "affectedUuids": [],
    "affectedName": "Sensor",
    "title": "Device offline",
    "desc": "The device is offline.",
    "severity": 2,
    "timestamps": [1766600000],
}


async def _receive_entries(hass, entries: list[dict]) -> None:
    hass.bus.async_fire(
        EVENT,
        {
            "control": f"dev/sps/io/{MESSAGE_CENTER}/getEntries/2",
            "value": json.dumps({"entries": entries}),
        },
    )
    await hass.async_block_till_done()


async def test_own_repair_issues_stay(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    api = SimpleNamespace(https_status=1, scheme="http", tls_hostname="example")
    update_https_issues(hass, mock_entry, api)
    create_public_key_issue(hass, mock_entry, Exception("changed"))

    await _receive_entries(hass, [])

    registry = ir.async_get(hass)
    for kind in (ISSUE_HTTPS_AVAILABLE, ISSUE_PUBLIC_KEY_CHANGED):
        assert registry.async_get_issue(DOMAIN, issue_id(kind, mock_entry))


async def test_missing_message_center_entry_is_cleared(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)
    registry = ir.async_get(hass)

    await _receive_entries(hass, [ENTRY])
    assert registry.async_get_issue(DOMAIN, "entry-1")

    await _receive_entries(hass, [])
    assert registry.async_get_issue(DOMAIN, "entry-1") is None


def _store_issue(hass, entry_uuid: str, data: dict) -> None:
    """Store a message center issue as another Miniserver or version would."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        entry_uuid,
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=MESSAGE_CENTER_ISSUE_KEY,
        data=data,
    )


async def test_issues_of_other_miniservers_stay(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)
    _store_issue(hass, "other-1", {"config_entry_id": "other-entry"})
    registry = ir.async_get(hass)

    await _receive_entries(hass, [ENTRY])
    await _receive_entries(hass, [])

    assert registry.async_get_issue(DOMAIN, "entry-1") is None
    assert registry.async_get_issue(DOMAIN, "other-1")


async def test_issue_without_owner_is_cleared(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """Older versions stored no config entry; these must not stay forever."""
    await setup_loxone_entry(mock_entry)
    _store_issue(hass, "old-1", {"entry": {}, "devices": []})

    await _receive_entries(hass, [])

    assert ir.async_get(hass).async_get_issue(DOMAIN, "old-1") is None


async def test_removing_the_entry_removes_only_its_issues(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)
    _store_issue(hass, "other-1", {"config_entry_id": "other-entry"})
    await _receive_entries(hass, [ENTRY])
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, "entry-1")

    await hass.config_entries.async_remove(mock_entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get_issue(DOMAIN, "entry-1") is None
    assert registry.async_get_issue(DOMAIN, "other-1")
