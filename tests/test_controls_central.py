"""CentralLightController: one light for all members."""

import asyncio
from unittest.mock import MagicMock

import pytest
from homeassistant.const import Platform

from custom_components.loxone.const import SENDDOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.central import member_ids

CENTRAL = {
    "type": "CentralLightController",
    "uuidAction": "central",
    "name": "All lights",
    "room": "",
    "cat": "",
    "details": {"controls": [{"uuid": "a", "id": 1}, {"uuid": "b", "id": 2}]},
}


def _member(name):
    return {
        "type": "LightControllerV2",
        "uuidAction": name,
        "name": name,
        "states": {"activeMoods": f"moods-{name}"},
        "subControls": {
            f"{name}/AI1": {"type": "Switch", "states": {"active": f"sw-{name}"}},
            f"{name}/AI2": {"type": "Dimmer", "states": {"position": f"dim-{name}"}},
        },
    }


def _light(central=CENTRAL):
    loxconfig = {"rooms": {}, "cats": {}, "controls": {"central": central, "a": _member("a"), "b": _member("b")}}
    ctx = SetupContext(hass=None, config_entry=None, miniserver=None, loxconfig=loxconfig, async_add_entities=None)
    entities = build_control_entities(Platform.LIGHT, ctx)
    lights = [e for e in entities if e.unique_id == "central"]
    for light in lights:
        light.hass = MagicMock()
        light.async_schedule_update_ha_state = MagicMock()
    return lights


def _receive(light, **values):
    data = {f"moods-{name}": value for name, value in values.items()}
    asyncio.run(light.event_handler(MagicMock(data=data)))


def test_one_visible_light():
    (light,) = _light()
    assert light.name == "All lights"
    assert light.entity_registry_visible_default is True


@pytest.mark.parametrize(("method", "command"), [("async_turn_on", "on"), ("async_turn_off", "reset")])
def test_switching_addresses_all_members(method, command):
    (light,) = _light()
    asyncio.run(getattr(light, method)())
    light.hass.bus.async_fire.assert_called_once_with(
        SENDDOMAIN, {"uuid": "central", "value": f"selectedcontrols/1,2/{command}"}
    )


def test_state_follows_the_members():
    (light,) = _light()
    assert light.is_on is None
    _receive(light, a="[778]")
    assert light.is_on is None  # the other member has not reported yet
    _receive(light, b="[778]")
    assert light.is_on is False
    _receive(light, b="[2]")
    assert light.is_on is True
    assert light.extra_state_attributes["members"] == [
        {"uuid": "a", "name": "a", "on": False},
        {"uuid": "b", "name": "b", "on": True},
    ]


def test_manual_mode_follows_the_circuits():
    (light,) = _light()
    _receive(light, b="[778]")
    asyncio.run(light.event_handler(MagicMock(data={"moods-a": "[]", "sw-a": 0.0, "dim-a": 0.0})))
    assert light.is_on is False
    # only a circuit changes, activeMoods is not part of the message
    asyncio.run(light.event_handler(MagicMock(data={"dim-a": 40.0})))
    assert light.is_on is True
    asyncio.run(light.event_handler(MagicMock(data={"dim-a": 0.0})))
    assert light.is_on is False


@pytest.mark.parametrize(("value", "expected"), [("[]", True), ("[0]", False), ("[778, 3]", True)])
def test_mood_lists(value, expected):
    (light,) = _light()
    _receive(light, a=value, b="[778]")
    assert light.is_on is expected


def test_unreadable_value_is_ignored():
    (light,) = _light()
    _receive(light, a="nonsense", b="[778]")
    assert light.is_on is None


def test_member_ids_skip_members_without_id():
    control = {"details": {"controls": [{"uuid": "a", "id": 3}, {"uuid": "b"}, "junk", {"uuid": "c", "id": "7"}]}}
    assert member_ids(control) == ["3", "7"]


def test_no_entity_without_member_ids():
    assert _light({**CENTRAL, "details": {"controls": [{"uuid": "a"}]}}) == []
