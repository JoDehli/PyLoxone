"""CentralLightController: member list, on/off buttons."""

import asyncio
from unittest.mock import MagicMock

from homeassistant.const import Platform

from custom_components.loxone.const import SENDDOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.central import member_ids, member_names

LOXCONFIG = {
    "rooms": {},
    "cats": {},
    "controls": {
        "central": {
            "type": "CentralLightController",
            "uuidAction": "central",
            "name": "All lights",
            "room": "",
            "cat": "",
            "details": {"controls": [{"uuid": "lamp1", "id": 1}, {"uuid": "unknown", "id": 2}]},
        },
        "lamp1": {"type": "Switch", "uuidAction": "lamp1", "name": "Lamp"},
    },
}


def _ctx(loxconfig=LOXCONFIG):
    return SetupContext(hass=None, config_entry=None, miniserver=None, loxconfig=loxconfig, async_add_entities=None)


def _entities(platform):
    return build_control_entities(platform, _ctx())


def test_member_names_use_structure_names_and_fall_back_to_uuid():
    central = LOXCONFIG["controls"]["central"]
    assert member_names(LOXCONFIG, central) == ["Lamp", "unknown"]


def test_buttons_have_unique_ids_names_and_icons():
    buttons = _entities(Platform.BUTTON)

    assert [b.unique_id for b in buttons] == ["central-cmd-on", "central-cmd-reset"]
    assert [b.name for b in buttons] == ["All lights On", "All lights Off"]
    assert [b.icon for b in buttons] == ["mdi:lightbulb-group", "mdi:lightbulb-group-off"]


def test_member_ids_skip_members_without_id():
    control = {"details": {"controls": [{"uuid": "a", "id": 3}, {"uuid": "b"}, "junk", {"uuid": "c", "id": "7"}]}}
    assert member_ids(control) == ["3", "7"]


def test_button_press_sends_selectedcontrols_with_all_member_ids():
    on, off = _entities(Platform.BUTTON)
    for button, command in ((on, "selectedcontrols/1,2/on"), (off, "selectedcontrols/1,2/reset")):
        button.hass = MagicMock()
        asyncio.run(button.async_press())
        button.hass.bus.async_fire.assert_called_once_with(SENDDOMAIN, {"uuid": "central", "value": command})


def test_members_sensor_counts_members_and_lists_them():
    (sensor,) = _entities(Platform.SENSOR)

    assert sensor.unique_id == "central"
    assert sensor.native_value == 2
    assert sensor.extra_state_attributes["controls"] == ["Lamp", "unknown"]


def test_no_buttons_without_member_ids():
    loxconfig = {
        "rooms": {},
        "cats": {},
        "controls": {
            "central": {**LOXCONFIG["controls"]["central"], "details": {"controls": [{"uuid": "lamp1"}]}},
        },
    }
    assert build_control_entities(Platform.BUTTON, _ctx(loxconfig)) == []
    (sensor,) = build_control_entities(Platform.SENSOR, _ctx(loxconfig))
    assert sensor.native_value == 1
