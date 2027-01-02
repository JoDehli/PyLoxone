"""CentralJalousie, CentralWindow and CentralGate: one cover for all members."""

import asyncio
import json
from unittest.mock import MagicMock

import pytest
from homeassistant.components.cover import CoverDeviceClass, CoverEntityFeature
from homeassistant.const import Platform

from custom_components.loxone.const import SENDDOMAIN, SUPPORT_SUN_AUTOMATION
from custom_components.loxone.controls import SetupContext, build_control_entities

MEMBER_STATES = {
    "Jalousie": ("position", "up", "down"),
    "Window": ("position", "direction"),
    "Gate": ("position", "active"),
}


def _cover(kind, *, ids=(1, 2), automatic=False, known=("a", "b")):
    controls = {
        name: {
            "type": kind,
            "uuidAction": name,
            "name": name.upper(),
            "details": {"isAutomatic": automatic},
            "states": {state: f"{state}-{name}" for state in MEMBER_STATES[kind]},
        }
        for name in known
    }
    controls["central"] = {
        "type": f"Central{kind}",
        "uuidAction": "central",
        "name": "All",
        "room": "",
        "cat": "",
        "details": {"controls": [{"uuid": u, "id": i} for u, i in zip(("a", "b"), ids, strict=True)]},
    }
    loxconfig = {"rooms": {}, "cats": {}, "controls": controls}
    ctx = SetupContext(hass=None, config_entry=None, miniserver=None, loxconfig=loxconfig, async_add_entities=None)
    covers = [e for e in build_control_entities(Platform.COVER, ctx) if e.unique_id == "central"]
    for cover in covers:
        cover.hass = MagicMock()
        cover.async_schedule_update_ha_state = MagicMock()
    return covers


def _receive(cover, data):
    asyncio.run(cover.event_handler(MagicMock(data=data)))


@pytest.mark.parametrize(
    ("kind", "method", "command"),
    [
        ("Jalousie", "async_open_cover", "FullUp"),
        ("Jalousie", "async_close_cover", "FullDown"),
        ("Jalousie", "async_stop_cover", "stop"),
        ("Jalousie", "quick_shade", "shade"),
        ("Jalousie", "enable_sun_automation", "auto"),
        ("Jalousie", "disable_sun_automation", "NoAuto"),
        ("Window", "async_open_cover", "fullopen"),
        ("Window", "async_close_cover", "fullclose"),
        ("Window", "async_stop_cover", "stop"),
        ("Gate", "async_open_cover", "open"),
        ("Gate", "async_close_cover", "close"),
        ("Gate", "async_stop_cover", "stop"),
    ],
)
def test_commands_address_all_members(kind, method, command):
    (cover,) = _cover(kind)
    asyncio.run(getattr(cover, method)())
    cover.hass.bus.async_fire.assert_called_once_with(
        SENDDOMAIN, {"uuid": "central", "value": f"selectedcontrols/1,2/{command}"}
    )


@pytest.mark.parametrize(("kind", "closed"), [("Jalousie", 1), ("Window", 0), ("Gate", 0)])
def test_state_follows_the_members(kind, closed):
    (cover,) = _cover(kind)
    opened = 1 - closed
    assert (cover.is_closed, cover.current_cover_position) == (None, None)
    _receive(cover, {"position-a": closed})
    assert (cover.is_closed, cover.current_cover_position) == (None, None)  # the other one has not reported yet
    _receive(cover, {"position-b": closed})
    assert (cover.is_closed, cover.current_cover_position) == (True, 0)
    _receive(cover, {"position-b": opened})
    assert (cover.is_closed, cover.current_cover_position) == (False, 50)
    _receive(cover, {"position-a": opened})
    assert (cover.is_closed, cover.current_cover_position) == (False, 100)


def test_end_position_only_if_all_members_are_there():
    """At 0 or 100 Home Assistant blocks the button for that direction."""
    (cover,) = _cover("Window")
    _receive(cover, {"position-a": 1, "position-b": 0.995})
    assert cover.current_cover_position == 99
    _receive(cover, {"position-a": 0, "position-b": 0.005})
    assert (cover.is_closed, cover.current_cover_position) == (False, 1)


def test_one_open_member_is_enough_for_open():
    (cover,) = _cover("Gate")
    _receive(cover, {"position-a": 0.5})
    assert cover.is_closed is False


@pytest.mark.parametrize(
    ("kind", "opening", "closing", "stopped"),
    [
        ("Jalousie", {"up-a": 1}, {"up-a": 0, "down-a": 1}, {"down-a": 0}),
        ("Window", {"direction-a": 1}, {"direction-a": -1}, {"direction-a": 0}),
        ("Gate", {"active-a": 1}, {"active-a": -1}, {"active-a": 0}),
    ],
)
def test_movement(kind, opening, closing, stopped):
    (cover,) = _cover(kind)
    for data, expected in ((opening, (True, False)), (closing, (False, True)), (stopped, (False, False))):
        _receive(cover, data)
        assert (cover.is_opening, cover.is_closing) == expected


def test_members_attribute():
    (cover,) = _cover("Jalousie")
    _receive(cover, {"position-a": 0.25})
    assert cover.extra_state_attributes["members"] == [
        {"uuid": "a", "name": "A", "position": 75},
        {"uuid": "b", "name": "B", "position": None},
    ]


def test_a_member_the_user_may_not_see_is_ignored():
    (cover,) = _cover("Window", known=("a",))
    _receive(cover, {"position-a": 0})
    assert cover.is_closed is True


def test_only_changes_write_the_state():
    (cover,) = _cover("Window")
    _receive(cover, {"other": 1})
    _receive(cover, {"position-a": 0.5})
    _receive(cover, {"position-a": 0.5})
    _receive(cover, {"position-a": "x"})
    cover.async_schedule_update_ha_state.assert_called_once()


def test_features_and_device_class():
    basic = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
    classes = {}
    for kind in MEMBER_STATES:
        (cover,) = _cover(kind)
        assert cover.supported_features & 0xFF == basic
        classes[kind] = cover.device_class
    assert classes == {
        "Jalousie": CoverDeviceClass.BLIND,
        "Window": CoverDeviceClass.WINDOW,
        "Gate": CoverDeviceClass.GATE,
    }
    assert not _cover("Jalousie")[0].supported_features & SUPPORT_SUN_AUTOMATION
    assert _cover("Jalousie", automatic=True)[0].supported_features & SUPPORT_SUN_AUTOMATION


def test_no_entity_without_member_ids():
    assert _cover("Gate", ids=(None, None)) == []


def test_attributes_are_translated():
    with open("custom_components/loxone/translations/en.json") as file:
        texts = json.load(file)["entity"]["cover"]["central_cover"]["state_attributes"]
    (cover,) = _cover("Gate")
    assert cover.extra_state_attributes.keys() - {"device_type", "platform", "uuid"} <= texts.keys()
