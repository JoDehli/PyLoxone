"""AudioZoneV2: state and setting sensors, and audio groups (structure file 17.3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from tests.spec_helpers import build, make_control, push

UUID = "a2000000-0000-0000-ffff000000000010"
FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3_harness.json"
KITCHEN = "a2000000-0000-0000-ffff000000000011"
TERRACE = "a2000000-0000-0000-ffff000000000012"


async def test_state_and_setting_sensors():
    control = make_control("AudioZoneV2", UUID, ["playState", "volume"], name="Parlour",
                           details={"speakerConfig": (1 << 2) | (1 << 9), "disableFeature": 0b00011,
                                    "groupName": "Downstairs", "playerGroup": "g-1",
                                    "groupObjects": [{"uuid": "other"}]})
    sensors = build(Platform.SENSOR, control).by_key()
    await push(list(sensors.values()), playState=2, volume=35)
    assert sensors["play_state"].native_value == "playing"
    assert sensors["volume_level"].native_value == 35
    assert sensors["speaker_config"].native_value == "Master speakers, Subwoofer"
    assert sensors["disabled_features"].native_value == "spotify, airplay"
    group = sensors["group"]
    assert group.native_value == "Downstairs"
    assert group.extra_state_attributes["player_group"] == "g-1"
    assert group.extra_state_attributes["zone_uuids"] == ["other"]


def test_no_group_no_group_sensor():
    control = make_control("AudioZoneV2", UUID, ["playState"], name="Parlour", details={"speakerConfig": 0})
    sensors = build(Platform.SENSOR, control).by_key()
    assert "group" not in sensors
    assert sensors["speaker_config"].native_value == "none"


def _zone(uuid, name, others):
    return {"name": name, "type": "AudioZoneV2", "uuidAction": uuid, "room": "", "cat": "",
            "details": {"groupName": "Downstairs", "playerGroup": "g-1",
                        "groupObjects": [{"uuid": other} for other in others]},
            "states": {"playState": f"{uuid}-play"}}


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    # Both zones of the group list each other.
    structure["controls"][KITCHEN] = _zone(KITCHEN, "Kitchen zone", [TERRACE])
    structure["controls"][TERRACE] = _zone(TERRACE, "Terrace zone", [KITCHEN])
    return structure


async def test_group_zones_below_the_first_zone(hass, mock_connection, mock_entry, enable_custom_integrations):
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    devices = dr.async_get(hass)
    kitchen = devices.async_get_device_by_identifier(("loxone", KITCHEN), mock_entry.entry_id)
    terrace = devices.async_get_device_by_identifier(("loxone", TERRACE), mock_entry.entry_id)
    assert terrace.via_device_id == kitchen.id
    assert kitchen.via_device_id is None  # no loop
    registry = er.async_get(hass)
    kitchen_player = registry.async_get_entity_id("media_player", "loxone", KITCHEN)
    terrace_player = registry.async_get_entity_id("media_player", "loxone", TERRACE)
    assert hass.states.get(kitchen_player).attributes["group_members"] == [kitchen_player, terrace_player]
    await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()
