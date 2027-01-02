"""The burglar alarm (``Alarm``): its actions, attributes and the pending state.

States and commands are those of the Structure File 17.0.
"""

from __future__ import annotations

import asyncio
import copy
from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pyloxone_api.connection import LoxoneConnection

ALARM = "alarm_control_panel.hall_entrance_alarm"
ALARM_UUID = "63746c3a-019c-96d6-ffff-0416c61726d30001c1"
SECURED = "alarm_control_panel.hall_home_alarm"
SECURED_UUID = "63746c3a-01a7-96d6-ffff-0416c61726d3000167"

STATES = {
    name: f"u-{name}"
    for name in ("armed", "level", "nextLevel", "nextLevelAt", "armedAt", "armedDelay", "disabledMove", "startTime")
}
ENTRIES = "u-entries"
STARTED = "2026-01-15 07:30:10"
LOG = "2026-01-15 07:00:00 Old|2026-01-15 07:30:10 Door|2026-01-15 07:31:00 Window"


@pytest.fixture
def loxapp3(loxapp3) -> dict:
    """One alarm with everything; one secured alarm that misses most states."""
    structure = copy.deepcopy(loxapp3)
    alarm = structure["controls"][ALARM_UUID]
    alarm["states"] = STATES
    alarm["details"] = {"presenceConnected": True}
    alarm["subControls"] = {
        f"{ALARM_UUID}/sensors": {
            "name": "Sensors",
            "type": "Tracker",
            "uuidAction": f"{ALARM_UUID}/sensors",
            "details": {"maxEntries": 40},
            "states": {"entries": ENTRIES},
        }
    }
    structure["controls"][SECURED_UUID]["isSecured"] = True
    return structure


@pytest.fixture
def secured_sent(monkeypatch) -> AsyncMock:
    send = AsyncMock()
    monkeypatch.setattr(LoxoneConnection, "send_secured_websocket_command", send)
    return send


@pytest.fixture
async def push(hass, mock_connection, mock_entry, setup_loxone_entry):
    """Set up the entry and return a function that sends state values the way
    the Miniserver does, through the message callback of the integration."""
    await setup_loxone_entry(mock_entry)

    async def _push(**values):
        message = {STATES.get(name, ENTRIES): value for name, value in values.items()}
        api = hass.data["loxone"][mock_entry.entry_id].api
        await api._fake_callback(message)  # noqa: SLF001
        await hass.async_block_till_done()
        return hass.states.get(ALARM)

    return _push


async def _call(hass, action, entity_id=ALARM, **data):
    await hass.services.async_call("loxone", action, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()
    # Commands are sent from a background task; a few loop turns let it finish.
    for _ in range(10):
        await asyncio.sleep(0)


# --- Actions ---------------------------------------------------------------

COMMANDS = [
    ("alarm_acknowledge", {}, "quit"),
    ("alarm_arm_now", {}, "on/1"),
    ("alarm_arm_now", {"motion_detection": True}, "on/1"),
    ("alarm_arm_now", {"motion_detection": False}, "on/0"),
    ("alarm_set_motion_detection", {"enabled": True}, "dismv/0"),
    ("alarm_set_motion_detection", {"enabled": False}, "dismv/1"),
]


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(("action", "data", "command"), COMMANDS)
async def test_actions_send_the_command(hass, mock_connection, secured_sent, action, data, command):
    await _call(hass, action, **data)
    assert mock_connection.sent == [{"uuid": ALARM_UUID, "value": command, "code": None}]
    secured_sent.assert_not_awaited()


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(("action", "data", "command"), COMMANDS)
async def test_secured_alarm_sends_the_code(hass, mock_connection, secured_sent, action, data, command):
    # A number, as YAML reads a code without quotes.
    await _call(hass, action, SECURED, code=1234, **data)
    secured_sent.assert_awaited_once_with(SECURED_UUID, command, "1234")
    assert mock_connection.sent == []


@pytest.mark.usefixtures("push")
@pytest.mark.parametrize(("action", "data", "command"), COMMANDS)
@pytest.mark.parametrize("code", [{}, {"code": ""}])
async def test_secured_alarm_needs_a_code(hass, mock_connection, secured_sent, action, data, command, code):
    with pytest.raises(ServiceValidationError, match="visualization password"):
        await _call(hass, action, SECURED, **data, **code)
    secured_sent.assert_not_awaited()
    assert mock_connection.sent == []


@pytest.mark.usefixtures("push")
async def test_secured_alarm_uses_the_default_code_of_the_entity(hass, secured_sent):
    er.async_get(hass).async_update_entity_options(SECURED, "alarm_control_panel", {"default_code": "abc"})
    await hass.async_block_till_done()
    await _call(hass, "alarm_acknowledge", SECURED)
    secured_sent.assert_awaited_once_with(SECURED_UUID, "quit", "abc")


@pytest.mark.usefixtures("push")
async def test_disarming_a_secured_alarm_needs_a_code(hass, secured_sent):
    with pytest.raises(ServiceValidationError, match="visualization password"):
        await hass.services.async_call("alarm_control_panel", "alarm_disarm", {"entity_id": SECURED}, blocking=True)
    secured_sent.assert_not_awaited()


@pytest.mark.usefixtures("push")
async def test_motion_detection_needs_a_value(hass, mock_connection):
    with pytest.raises(vol.Invalid):
        await _call(hass, "alarm_set_motion_detection")
    assert mock_connection.sent == []


# --- Attributes ------------------------------------------------------------

NEW_ATTRIBUTES = {
    "alarm_level",
    "next_alarm_level",
    "alarm_started",
    "triggered_by",
    "motion_detection",
    "motion_detection_available",
}


@pytest.mark.usefixtures("push")
async def test_attributes_before_the_first_value(hass):
    attributes = hass.states.get(ALARM).attributes
    assert {name: attributes[name] for name in NEW_ATTRIBUTES} == {
        **dict.fromkeys(NEW_ATTRIBUTES),
        "motion_detection_available": True,
    }
    assert attributes["history_max_entries"] == 40


@pytest.mark.usefixtures("push")
async def test_only_the_states_the_control_has(hass):
    attributes = hass.states.get(SECURED).attributes
    assert NEW_ATTRIBUTES & set(attributes) == {"alarm_level"}


@pytest.mark.parametrize(
    ("value", "name"),
    [
        (0.0, "none"),
        (1.0, "silent"),
        (2.0, "acoustic"),
        (3.0, "optical"),
        (4.0, "internal"),
        (5.0, "external"),
        (6.0, "remote"),
        (7.0, None),
    ],
)
async def test_levels(push, value, name):
    attributes = (await push(level=value, nextLevel=value)).attributes
    assert attributes["alarm_level"] == name
    assert attributes["next_alarm_level"] == name
    assert attributes["level"] == value


async def test_motion_detection(push):
    assert (await push(disabledMove=1.0)).attributes["motion_detection"] is False
    assert (await push(disabledMove=0.0)).attributes["motion_detection"] is True


@pytest.mark.parametrize("order", [("startTime", "entries"), ("entries", "startTime")])
async def test_start_and_triggers_in_any_order(hass, push, order):
    await hass.config.async_set_time_zone("Europe/Vienna")
    values = {"startTime": STARTED, "entries": LOG}
    first, second = order
    assert (await push(**{first: values[first]})).attributes["triggered_by"] is None
    attributes = (await push(**{second: values[second]})).attributes
    assert attributes["alarm_started"] == "2026-01-15T07:30:10+01:00"
    assert attributes["triggered_by"] == ["Door", "Window"]


async def test_a_new_entry_and_the_end_of_the_alarm(push):
    # One message, as after a start; the level is no placeholder zero.
    await push(level=1.0, startTime=STARTED, entries=LOG)
    attributes = (await push(entries=f"{LOG}|2026-01-15 07:32:00 Cellar")).attributes
    assert attributes["triggered_by"] == ["Window", "Cellar"]
    attributes = (await push(startTime="")).attributes
    assert attributes["alarm_started"] is None
    assert attributes["triggered_by"] == []


# --- State -----------------------------------------------------------------


async def test_pending_before_the_first_level(push):
    # The Miniserver may keep ``armedAt`` of an armed alarm.
    assert (await push(armed=1.0, armedAt=1768458000, level=0.0, nextLevel=1.0)).state == "pending"
    assert (await push(level=1.0, nextLevel=2.0)).state == "triggered"


async def test_an_armed_alarm_is_not_arming(push):
    assert (await push(armed=0.0, armedAt=1768458000, armedDelay=20.0)).state == "arming"
    assert (await push(armed=1.0)).state == "armed_away"


async def test_pending_ends_with_the_next_level(push):
    assert (await push(armed=1.0, nextLevel=1.0)).state == "pending"
    assert (await push(nextLevel=0.0)).state == "armed_away"


async def test_only_an_armed_alarm_is_pending(push):
    assert (await push(nextLevel=1.0)).state == "unknown"
    assert (await push(armed=0.0)).state == "disarmed"
