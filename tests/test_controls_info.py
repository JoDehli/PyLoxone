"""Application, MsShortcut, SystemScheme, and the unnamed text cells of a scheme.

A parking scheme in a real installation places about 50 text cells called "-"
on its image. They become sensors named after the scheme and their position,
start disabled and live on the scheme's device. Uses the harness structure.
"""

from __future__ import annotations

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.controls.info import has_meaningful_name

APPLICATION = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6001"
SHORTCUT = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6002"
TRUST_SHORTCUT = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6003"
SCHEME = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6004"
NAMED = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6005"
CELL_TEXT = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6006"
CELL_STATE = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6007"
ORPHAN = "5e1ec704-0020-4a7b-9c3d-1a2b3c4d6008"


@pytest.fixture
async def setup(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    return mock_connection


def _entry(hass, uuid):
    registry = er.async_get(hass)
    return registry.async_get(registry.async_get_entity_id("sensor", "loxone", uuid))


def _state(hass, uuid):
    return hass.states.get(_entry(hass, uuid).entity_id)


@pytest.mark.parametrize(("name", "expected"), [("-", False), (" - ", False), ("", False), ("A", True), ("98", True)])
def test_has_meaningful_name(name, expected):
    assert has_meaningful_name(name) is expected


async def test_application(hass, setup):
    state = _state(hass, APPLICATION)
    assert state.state == "https://camera.local"
    assert state.attributes["icon_color"] == "#FF0000"


async def test_ms_shortcut(hass, setup):
    state = _state(hass, SHORTCUT)
    assert state.state == "192.168.1.20"
    assert state.attributes["remote_url"] == "dns.example"
    assert state.attributes["trust"] is False

    trust = _state(hass, TRUST_SHORTCUT)
    assert trust.state == "504F99887766"
    assert trust.attributes["trust"] is True


async def test_system_scheme(hass, setup):
    state = _state(hass, SCHEME)
    assert state.state == "Free Places"
    assert state.attributes["controls"] == [
        "Free Places", "not-visible-uuid", "Parking Reservations 3", "Parking Reservations 4",
    ]
    assert state.attributes["image_version"] == 3


async def test_named_text_is_unchanged(hass, setup):
    entry = _entry(hass, NAMED)
    assert entry.original_name == "Free Places"
    assert entry.disabled_by is None
    assert "original_name" not in _state(hass, NAMED).attributes


async def test_unnamed_scheme_cells(hass, setup):
    scheme_device = _entry(hass, SCHEME).device_id
    for uuid, name in ((CELL_TEXT, "Parking Reservations 3"), (CELL_STATE, "Parking Reservations 4")):
        entry = _entry(hass, uuid)
        assert entry.original_name == name
        assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert entry.device_id == scheme_device
    assert dr.async_get(hass).async_get(scheme_device).model == "SystemScheme"


async def test_unnamed_text_without_scheme(hass, setup):
    entry = _entry(hass, ORPHAN)
    assert entry.original_name == "InfoOnlyText 5e1ec704"
    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_existing_cell_keeps_entity_id_and_stays_enabled(
    hass, mock_connection, mock_entry, setup_loxone_entry, loxapp3
):
    """An install that already has the "-" sensor only sees a new name."""
    mock_entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor", "loxone", CELL_TEXT, config_entry=mock_entry, suggested_object_id="old_cell", original_name="-"
    )
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()

    mock_connection.feed(loxapp3["controls"][CELL_TEXT]["states"]["text"], "ABC 1234")
    await hass.async_block_till_done()
    entry = _entry(hass, CELL_TEXT)
    assert entry.entity_id == "sensor.old_cell"
    assert entry.disabled_by is None
    state = hass.states.get("sensor.old_cell")
    assert state.state == "ABC 1234"
    assert state.attributes["friendly_name"] == "Parking Reservations 3"
    assert state.attributes["original_name"] == "-"
    assert state.attributes["system_scheme"] == "Parking Reservations"
    assert state.attributes["scheme_position"] == 3
