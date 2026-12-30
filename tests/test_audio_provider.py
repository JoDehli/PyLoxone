"""Option ``audio_provider``: who creates the AudioZoneV2 media players."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

ZONE_UUID = "63746c3a-01b6-9726-ffff-f75722041756000182"  # AudioZoneV2 in LoxAPP3_harness.json



def _external_entry(entry):
    """The entry with the option already set, before it is added to hass."""
    object.__setattr__(entry, "options", {**entry.options, "audio_provider": "external"})
    return entry


def _zone(hass):
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("media_player", "loxone", ZONE_UUID)
    return registry.async_get(entity_id) if entity_id else None


def _loaded_ids(hass):
    """Entity IDs of the entities that are really loaded, not just restored."""
    return {s.entity_id for s in hass.states.async_all() if not s.attributes.get("restored")}


def _issue(hass, entry):
    return ir.async_get(hass).async_get_issue("loxone", f"audio_provider_missing_{entry.entry_id}")


async def _set_option(hass, entry, value):
    """Change the option the way a user does; the entry reloads by itself."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "connection": {},
            "lights": {},
            "room_controller": {},
            "audio": {"audio_provider": value},
            "sensor_device_classes": {},
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["audio_provider"] == value
    assert entry.state is ConfigEntryState.LOADED


async def test_switch_to_external_and_back(hass, mock_connection, mock_entry, setup_loxone_entry):
    entry = await setup_loxone_entry(mock_entry)  # no audio_provider stored: builtin
    before = _loaded_ids(hass)
    zone = _zone(hass)
    assert zone.entity_id in before
    er.async_get(hass).async_update_entity(zone.entity_id, name="My speaker")

    await _set_option(hass, entry, "external")
    assert _loaded_ids(hass) == before - {zone.entity_id}
    assert _zone(hass).entity_id == zone.entity_id
    assert _issue(hass, entry) is not None

    await _set_option(hass, entry, "builtin")
    assert _loaded_ids(hass) == before
    assert _zone(hass).entity_id == zone.entity_id
    assert _zone(hass).name == "My speaker"
    assert _issue(hass, entry) is None


async def test_registry_entry_can_move_to_the_other_integration(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """The order agreed for the migration: external, reload, move the entry."""
    entry = await setup_loxone_entry(mock_entry)
    zone = _zone(hass)
    registry = er.async_get(hass)
    registry.async_update_entity(zone.entity_id, name="My speaker")
    audio = MockConfigEntry(domain="loxone_audio")
    audio.add_to_hass(hass)

    with pytest.raises(ValueError, match="haven't been loaded"):
        registry.async_update_entity_platform(
            zone.entity_id, "loxone_audio", new_config_entry_id=audio.entry_id
        )

    await _set_option(hass, entry, "external")
    moved = registry.async_update_entity_platform(
        zone.entity_id, "loxone_audio", new_config_entry_id=audio.entry_id
    )
    assert (moved.entity_id, moved.unique_id, moved.name) == (zone.entity_id, ZONE_UUID, "My speaker")
    assert moved.platform == "loxone_audio"
    assert moved.config_entry_id == audio.entry_id


@pytest.mark.parametrize(
    ("state", "disabled_by", "expected"),
    [
        (ConfigEntryState.LOADED, None, False),
        (ConfigEntryState.SETUP_ERROR, None, True),
        (ConfigEntryState.SETUP_RETRY, None, True),
        (ConfigEntryState.NOT_LOADED, ConfigEntryDisabler.USER, True),
        (ConfigEntryState.SETUP_IN_PROGRESS, None, False),
    ],
)
async def test_issue_depends_on_the_other_entry(
    hass, mock_connection, mock_entry, setup_loxone_entry, state, disabled_by, expected
):
    MockConfigEntry(domain="loxone_audio", state=state, disabled_by=disabled_by).add_to_hass(hass)
    entry = await setup_loxone_entry(_external_entry(mock_entry))
    assert (_issue(hass, entry) is not None) is expected


async def test_issue_follows_state_changes(hass, mock_connection, mock_entry, setup_loxone_entry):
    entry = await setup_loxone_entry(_external_entry(mock_entry))
    assert _issue(hass, entry) is not None

    audio = MockConfigEntry(domain="loxone_audio")
    audio.add_to_hass(hass)
    audio.mock_state(hass, ConfigEntryState.LOADED)
    assert _issue(hass, entry) is None
    audio.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
    audio.mock_state(hass, ConfigEntryState.NOT_LOADED)
    audio.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    assert _issue(hass, entry) is None  # a reload is not a failure
    audio.mock_state(hass, ConfigEntryState.SETUP_ERROR)
    assert _issue(hass, entry) is not None
    audio.mock_state(hass, ConfigEntryState.LOADED)
    assert _issue(hass, entry) is None

    audio.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await hass.config_entries.async_remove(audio.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _issue(hass, entry) is None


async def test_no_issue_before_home_assistant_has_started(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    hass.set_state(CoreState.starting)
    entry = await setup_loxone_entry(_external_entry(mock_entry))
    audio = MockConfigEntry(domain="loxone_audio")
    audio.add_to_hass(hass)
    audio.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    assert _issue(hass, entry) is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert _issue(hass, entry) is not None
