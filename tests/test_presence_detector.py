"""The PresenceDetector: attributes from its states, and the presence actions.

States and commands are those of the Structure File 17.0; activeUntil and
lockedUntil were seen on a Miniserver.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.binary_sensor import LoxonePresenceSensor

PRESENCE = "63746c3a-014c-96c6-ffff-761792050726000076"
SMOKE = "63746c3a-0152-9746-ffff-26f6f6d20536000082"
STATES = {
    "active": "u-active",
    "activeSince": "u-since",
    "locked": "u-locked",
    "infoText": "u-info",
    "time": "u-time",
    "activeUntil": "u-active-until",
    "lockedUntil": "u-locked-until",
}


def _sensor(states=STATES):
    sensor = LoxonePresenceSensor(
        {"uuidAction": "u", "name": "Room", "type": "presence", "room": "r", "cat": "c", "states": states, "details": {}}
    )
    sensor.writes = 0

    def write() -> None:
        sensor.writes += 1

    sensor.async_schedule_update_ha_state = write
    return sensor


def _event(sensor, **values):
    asyncio.run(sensor.event_handler(SimpleNamespace(data={STATES[name]: value for name, value in values.items()})))


def test_attributes():
    sensor = _sensor()
    _event(sensor, active=1.0, activeSince=3600, locked=1, infoText="Alarm", time=900)
    attributes = sensor.extra_state_attributes
    assert sensor.is_on is True
    assert attributes["active_since"] == "2009-01-01T01:00:00+00:00"
    assert attributes["locked"] is True
    assert attributes["locked_reason"] == "Alarm"
    assert attributes["overrun_time"] == 900
    assert sensor.writes == 1


def test_end_times():
    sensor = _sensor()
    _event(sensor, active=0.0, activeUntil=0, locked=1, lockedUntil=7200)
    attributes = sensor.extra_state_attributes
    assert attributes["active_until"] is None
    assert attributes["locked_until"] == "2009-01-01T02:00:00+00:00"


def test_no_reason_without_a_lock():
    """An unlocked block reports the text "Off / Lock"."""
    sensor = _sensor()
    _event(sensor, active=0.0, locked=0, infoText="Off / Lock")
    assert sensor.extra_state_attributes["locked_reason"] is None
    _event(sensor, locked=1)
    assert sensor.extra_state_attributes["locked_reason"] == "Off / Lock"


def test_a_value_on_its_own_updates_the_state():
    sensor = _sensor()
    _event(sensor, active=1.0, activeSince=3600, locked=1, infoText="Alarm")
    _event(sensor, activeSince=0, infoText="")
    assert sensor.is_on is True
    assert sensor.extra_state_attributes["active_since"] is None
    assert sensor.extra_state_attributes["locked_reason"] is None
    assert sensor.writes == 2


def test_only_the_states_the_control_has():
    attributes = _sensor({"active": "u-active", "time": "u-time"}).extra_state_attributes
    assert attributes["overrun_time"] is None
    assert not {"active_since", "active_until", "locked", "locked_until", "locked_reason"} & set(attributes)


async def _call(hass, action, uuid, duration):
    entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", "loxone", uuid)
    await hass.services.async_call("loxone", action, {"entity_id": entity_id, "duration": duration}, blocking=True)
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("action", "command"),
    [
        ("activate_presence", "presence/5400"),
        ("deactivate_presence", "deactivate/5400"),
        ("set_presence_overrun_time", "time/5400"),
    ],
)
async def test_actions_send_seconds(hass, mock_connection, mock_entry, setup_loxone_entry, action, command):
    await setup_loxone_entry(mock_entry)
    await _call(hass, action, PRESENCE, {"hours": 1, "minutes": 30})
    assert mock_connection.sent == [{"uuid": PRESENCE, "value": command, "code": None}]


def test_activating_lifts_a_deactivation_first():
    sensor = _sensor()
    sent: list[str] = []
    sensor.send = sent.append
    _event(sensor, active=0.0, lockedUntil=7200)
    sensor.activate_presence(timedelta(seconds=30))
    assert sent == ["deactivate/0", "presence/30"]
    sent.clear()
    _event(sensor, lockedUntil=0)
    sensor.activate_presence(timedelta(seconds=30))
    assert sent == ["presence/30"]


async def test_actions_need_a_duration(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    with pytest.raises(vol.Invalid):
        await _call(hass, "deactivate_presence", PRESENCE, 0)
    assert mock_connection.sent == []


async def test_actions_reject_other_sensors(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    with pytest.raises(ServiceValidationError, match="not a Loxone presence detector"):
        await _call(hass, "activate_presence", SMOKE, 60)
    assert mock_connection.sent == []


def test_overrun_time_that_the_logic_sets():
    sensor = _sensor()
    sensor.control["details"] = {"parameterConnections": 1}
    sensor.entity_id = "binary_sensor.room"
    with pytest.raises(ServiceValidationError, match="Loxone Config"):
        sensor.set_presence_overrun_time(timedelta(minutes=15))
