"""UpDownLeftRight (digital and analog), Webpage and Tracker controls."""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.const import STATE_UNKNOWN, Platform

from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.controls.info import parse_tracker_entries

LOXCONFIG = {
    "rooms": {},
    "cats": {},
    "controls": {
        "stair": {
            "type": "UpDownDigital",
            "uuidAction": "stair",
            "name": "Stairwell",
            "room": "",
            "cat": "",
        },
        "lr": {
            "type": "LeftRightDigital",
            "uuidAction": "lr",
            "name": "Blind",
            "room": "",
            "cat": "",
        },
        "dimmer": {
            "type": "UpDownAnalog",
            "uuidAction": "dimmer",
            "name": "Volume",
            "room": "",
            "cat": "",
            "details": {"min": 0, "max": 10, "step": 2, "format": "%.0f"},
            "states": {"value": "v", "error": "err"},
        },
        "web": {
            "type": "Webpage",
            "uuidAction": "web",
            "name": "Camera",
            "room": "",
            "cat": "",
            "details": {"url": "http://cam/low", "urlHd": "http://cam/hd"},
        },
        "tracker": {
            "type": "Tracker",
            "uuidAction": "tracker",
            "name": "Device Tracker",
            "room": "",
            "cat": "",
            "details": {"maxEntries": 5},
            "states": {"entries": "t"},
        },
    },
}


@pytest.fixture(autouse=True)
def _no_state_write():
    """Entities are not added to a running hass here; the state write is a no-op."""
    with patch("homeassistant.helpers.entity.Entity.async_write_ha_state"):
        yield


def _ctx():
    return SetupContext(hass=None, config_entry=None, miniserver=None, loxconfig=LOXCONFIG, async_add_entities=None)


def _entities(platform):
    return build_control_entities(platform, _ctx())


def _by_id(entities):
    return {e.unique_id: e for e in entities}


def _send(switch, method):
    switch.hass = MagicMock()
    asyncio.run(getattr(switch, method)())
    return [c.args[1]["value"] for c in switch.hass.bus.async_fire.call_args_list]


# --- digital up/down -------------------------------------------------------------


def test_digital_inputs_make_two_switches_each():
    switches = _by_id(_entities(Platform.SWITCH))

    assert {"stair-up", "stair-down", "lr-right", "lr-left"} <= set(switches)
    assert switches["stair-up"].name == "Stairwell Up"
    assert switches["lr-left"].name == "Blind Left"


def test_up_down_send_up_and_down_commands():
    switches = _by_id(_entities(Platform.SWITCH))

    assert _send(switches["stair-up"], "async_turn_on") == ["UpOn"]
    assert _send(switches["stair-up"], "async_turn_off") == ["UpOff"]
    assert _send(switches["stair-down"], "async_turn_on") == ["DownOn"]


def test_left_right_follow_the_spec_output_mapping():
    """Spec: UpOn drives the up/right output, DownOn the down/left output."""
    switches = _by_id(_entities(Platform.SWITCH))

    assert _send(switches["lr-right"], "async_turn_on") == ["UpOn"]
    assert _send(switches["lr-left"], "async_turn_on") == ["DownOn"]


def test_turning_one_direction_on_turns_the_other_off():
    switches = _by_id(_entities(Platform.SWITCH))
    up, down = switches["stair-up"], switches["stair-down"]
    up.hass = down.hass = MagicMock()

    asyncio.run(up.async_turn_on())
    assert (up.is_on, down.is_on) == (True, False)

    asyncio.run(down.async_turn_on())
    assert (up.is_on, down.is_on) == (False, True)


# --- analog up/down ----------------------------------------------------------------


def test_analog_input_is_a_number_with_range_from_details():
    (number,) = [e for e in _entities(Platform.NUMBER) if e.unique_id == "dimmer"]

    assert (number.native_min_value, number.native_max_value, number.native_step) == (0, 10, 2)


def test_analog_error_state_makes_value_unknown():
    (number,) = [e for e in _entities(Platform.NUMBER) if e.unique_id == "dimmer"]
    number._state = 4
    with patch.object(number, "schedule_update_ha_state"):
        asyncio.run(number.event_handler(SimpleNamespace(data={"err": 1, "v": 7})))

    assert number.native_value == STATE_UNKNOWN


def test_analog_value_without_error_is_taken():
    (number,) = [e for e in _entities(Platform.NUMBER) if e.unique_id == "dimmer"]
    with patch.object(number, "schedule_update_ha_state"):
        asyncio.run(number.event_handler(SimpleNamespace(data={"err": 0, "v": 6})))

    assert number.native_value == 6


# --- Webpage ----------------------------------------------------------------------


def test_webpage_shows_low_res_url_and_hd_as_attribute():
    (sensor,) = [e for e in _entities(Platform.SENSOR) if e.unique_id == "web"]

    assert sensor.native_value == "http://cam/low"
    assert sensor.extra_state_attributes["url_hd"] == "http://cam/hd"


# --- Tracker ----------------------------------------------------------------------


def test_parse_tracker_entries_splits_on_pipe_and_breaks_lines_on_x14():
    text = "first\x14line|second||  |third"

    assert parse_tracker_entries(text) == ["first\nline", "second", "third"]


def test_tracker_counts_entries_and_exposes_them():
    (sensor,) = [e for e in _entities(Platform.SENSOR) if e.unique_id == "tracker"]
    assert sensor.native_value == 0

    with patch.object(sensor, "async_write_ha_state"):
        asyncio.run(sensor.event_handler(SimpleNamespace(data={"t": "a|b|c"})))

    assert sensor.native_value == 3
    attributes = sensor.extra_state_attributes
    assert attributes["entries"] == ["a", "b", "c"]
    assert attributes["max_entries"] == 5


def test_tracker_ignores_events_for_other_states():
    (sensor,) = [e for e in _entities(Platform.SENSOR) if e.unique_id == "tracker"]
    with patch.object(sensor, "async_write_ha_state") as write:
        asyncio.run(sensor.event_handler(SimpleNamespace(data={"other": "x"})))

    write.assert_not_called()
    assert sensor.native_value == 0
