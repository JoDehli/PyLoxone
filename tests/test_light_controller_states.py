"""LightControllerV2: mood select, active moods, next / previous mood, daylight, master sub-components."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.controls.lights import master_uuids
from tests.spec_helpers import build, make_control, push

FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3_harness.json"
UUID = "1c200000-0000-0000-ffff000000000001"
MOODS = json.dumps([{"id": 1, "name": "Bright"}, {"id": 2, "name": "Cosy"}, {"id": 778, "name": "Off"}])
STATES = ["moodList", "activeMoods", "favoriteMoods", "additionalMoods", "daylightConfig"]
CONTROL = make_control("LightControllerV2", UUID, STATES, name="Living")


async def test_mood_select_and_sensors():
    selects = build(Platform.SELECT, CONTROL)
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    (mood,) = selects
    await push([mood, *sensors.values()], moodList=MOODS, activeMoods="[2]", favoriteMoods="[1,2]",
               additionalMoods="[778]", daylightConfig=json.dumps({"from": 420, "until": 1260, "mode": 1,
                                                                   "type": {"AI1": 4}}))
    assert mood.options == ["Bright", "Cosy", "Off"]
    assert mood.current_option == "Cosy"
    assert mood.extra_state_attributes["favorite_moods"] == ["Bright", "Cosy"]
    await mood.async_select_option("Off")
    assert selects.sent == ["changeTo/778"]
    assert sensors["active-moods"].native_value == "Cosy"
    assert sensors["daylight"].native_value == "07:00-21:00"
    assert sensors["daylight"].extra_state_attributes["circuits"] == {"AI1": "direct"}
    await push([mood, *sensors.values()], activeMoods="[1,2]")
    assert mood.current_option is None  # several moods
    assert sensors["active-moods"].native_value == "Bright, Cosy"
    await push([sensors["active-moods"]], activeMoods="[]")
    assert sensors["active-moods"].native_value == "Manual"


async def test_next_and_previous_mood():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["plus", "minus"]


def test_master_uuids_from_the_details_or_the_key():
    control = {"details": {"masterValue": "a", "masterColor": "b"},
               "subControls": {"a": {}, "b": {}, f"{UUID}/AI1": {}}}
    assert master_uuids(control) == {"masterValue": "a", "masterColor": "b"}
    legacy = {"details": {}, "subControls": {f"{UUID}/masterValue": {}}}
    assert master_uuids(legacy) == {"masterValue": f"{UUID}/masterValue"}


@pytest.fixture
def loxapp3() -> dict:
    structure = json.loads(FIXTURE.read_text(encoding="utf-8"))
    master_value, master_color = f"{UUID}/masterValue", f"{UUID}/masterColor"
    structure["controls"][UUID] = {
        "name": "Living", "type": "LightControllerV2", "uuidAction": UUID, "room": "", "cat": "",
        "details": {"masterValue": master_value, "masterColor": master_color},
        "states": {"moodList": f"{UUID}-moods", "activeMoods": f"{UUID}-active"},
        "subControls": {
            master_value: {"name": "Brightness", "type": "Dimmer", "uuidAction": master_value,
                           "states": {"position": f"{UUID}-mv-pos", "min": f"{UUID}-mv-min",
                                      "max": f"{UUID}-mv-max", "step": f"{UUID}-mv-step"}},
            master_color: {"name": "Colour", "type": "ColorPickerV2", "uuidAction": master_color,
                           "details": {"pickerType": "Rgb"},
                           "states": {"color": f"{UUID}-mc-color", "sequence": f"{UUID}-mc-seq",
                                      "sequenceColorIdx": f"{UUID}-mc-idx"}},
        },
    }
    return structure


async def test_master_lights(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    brightness = registry.async_get(registry.async_get_entity_id("light", "loxone", f"{UUID}/masterValue"))
    color = registry.async_get(registry.async_get_entity_id("light", "loxone", f"{UUID}/masterColor"))
    assert brightness.disabled_by is None and color.disabled_by is None
    controller = dr.async_get(hass).async_get_device_by_identifier(("loxone", UUID), mock_entry.entry_id)
    assert brightness.device_id == controller.id and color.device_id == controller.id
    assert brightness.original_name.endswith("Master brightness")
    assert color.original_name.endswith("Master color")
    for state, value in (("min", 0), ("max", 100), ("pos", 30)):
        mock_connection.feed(f"{UUID}-mv-{state}", value)
    await hass.async_block_till_done()
    assert hass.states.get(brightness.entity_id).state == "on"
    await hass.services.async_call("light", "turn_on", {"entity_id": brightness.entity_id, "brightness": 255},
                                   blocking=True)
    assert [c["value"] for c in mock_connection.sent if c["uuid"] == f"{UUID}/masterValue"] == [100]
