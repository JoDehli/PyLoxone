"""The SmokeAlarm: its further attributes, and the smoke alarm actions.

States and commands are those of the Structure File 17.0. They are not checked
on a real Miniserver yet.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.loxone.binary_sensor import SMOKE_ALARM_NEXT_LEVELS
from custom_components.loxone.controls import basic

PRESENCE = "63746c3a-014c-96c6-ffff-761792050726000076"
SMOKE = "63746c3a-0152-9746-ffff-26f6f6d20536000082"
STATES = {
    name: f"u-{name}"
    for name in (
        "level",
        "alarmCause",
        "nextLevel",
        "acousticAlarm",
        "testAlarm",
        "areAlarmSignalsOff",
        "startTime",
        "timeServiceMode",
    )
}
TRACKER = {"u/sensors": {"type": "Tracker", "details": {"maxEntries": 50}, "states": {"entries": "u-entries"}}}
STARTED = "2026-01-15 07:30:10"
LOG = "2026-01-15 07:00:00 Old|2026-01-15 07:30:10 Kitchen|2026-01-15 07:31:00 Cellar"


@pytest.fixture
def vienna():
    before = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Vienna"))
    yield
    dt_util.set_default_time_zone(before)


def _alarm(states=STATES, sub_controls=TRACKER):
    """Made by the factory, which changes the type of the control."""
    (alarm,) = basic._smoke(  # noqa: SLF001
        {
            "uuidAction": "u",
            "name": "Fire alarm",
            "type": "SmokeAlarm",
            "room": "r",
            "cat": "c",
            "states": states,
            "details": {},
            "subControls": sub_controls,
        },
        None,
    )
    alarm.writes = 0

    def write() -> None:
        alarm.writes += 1

    alarm.async_schedule_update_ha_state = write
    return alarm


def _event(alarm, **values):
    asyncio.run(alarm.event_handler(SimpleNamespace(data={f"u-{name}": value for name, value in values.items()})))
    return alarm.extra_state_attributes


NEW_ATTRIBUTES = {
    "next_alarm_level",
    "alarm_started",
    "triggered_by",
    "acoustic_alarm",
    "test_alarm",
    "signals_off",
    "service_mode",
    "service_mode_until",
}


def test_attributes_are_none_before_the_first_value():
    attributes = _alarm().extra_state_attributes
    assert {attributes[name] for name in NEW_ATTRIBUTES} == {None}
    assert attributes["history_max_entries"] == 50


def test_only_the_states_the_control_has():
    attributes = _alarm({"level": "u-level"}, {}).extra_state_attributes
    assert not (NEW_ATTRIBUTES | {"history_max_entries"}) & set(attributes)


def test_no_triggers_without_a_log():
    attributes = _event(_alarm(sub_controls={}), startTime=STARTED)
    assert attributes["alarm_started"] is not None
    assert "triggered_by" not in attributes


def test_one_state_for_one_message(vienna):
    alarm = _alarm()
    attributes = _event(
        alarm,
        level=2.0,
        alarmCause=1.0,
        nextLevel=5.0,
        acousticAlarm=1.0,
        testAlarm=0.0,
        areAlarmSignalsOff=0.0,
        startTime=STARTED,
        timeServiceMode=0.0,
        entries=LOG,
    )
    assert alarm.writes == 1
    assert alarm.is_on is True
    assert attributes["alarm_level"] == "main_alarm"
    assert attributes["alarm_causes"] == ["smoke"]
    assert attributes["next_alarm_level"] == "external"
    assert attributes["acoustic_alarm"] is True
    assert attributes["test_alarm"] is False
    assert attributes["signals_off"] is False
    assert attributes["alarm_started"] == "2026-01-15T07:30:10+01:00"
    assert attributes["triggered_by"] == ["Kitchen", "Cellar"]


def test_values_without_the_level_are_written_once():
    alarm = _alarm()
    _event(alarm, alarmCause=1.0, testAlarm=1.0, entries=LOG)
    assert alarm.writes == 1
    assert alarm.is_on is None
    _event(alarm, other=1.0)
    assert alarm.writes == 1


@pytest.mark.parametrize("order", [("startTime", "entries"), ("entries", "startTime")])
def test_triggers_in_any_order_of_arrival(order):
    values = {"startTime": STARTED, "entries": LOG}
    alarm = _alarm()
    assert _event(alarm, **{order[0]: values[order[0]]})["triggered_by"] is None
    assert _event(alarm, **{order[1]: values[order[1]]})["triggered_by"] == ["Kitchen", "Cellar"]
    # A further trigger, then the end of the alarm.
    attributes = _event(alarm, entries=f"{LOG}|2026-01-15 07:32:00 Attic")
    assert attributes["triggered_by"] == ["Cellar", "Attic"]
    attributes = _event(alarm, startTime="")
    assert attributes["alarm_started"] is None
    assert attributes["triggered_by"] == []


@pytest.mark.parametrize(("value", "level"), [*SMOKE_ALARM_NEXT_LEVELS.items(), ("3", "optical"), (7.0, None)])
def test_next_level(value, level):
    assert _event(_alarm(), nextLevel=value)["next_alarm_level"] == level


@pytest.mark.parametrize(("value", "expected"), [(1.0, True), (0.0, False), ("0", False), ("text", None)])
def test_flags(value, expected):
    attributes = _event(_alarm(), acousticAlarm=value, testAlarm=value, areAlarmSignalsOff=value)
    assert [attributes[name] for name in ("acoustic_alarm", "test_alarm", "signals_off")] == [expected] * 3


@pytest.mark.parametrize(
    ("value", "active", "until"),
    [
        (0.0, False, None),
        (90.0, True, "2026-01-15T08:01:30+01:00"),
        (99999.0, True, None),
        ("text", None, None),
    ],
)
def test_service_mode(vienna, freezer, value, active, until):
    freezer.move_to("2026-01-15 07:00:00")
    attributes = _event(_alarm(), timeServiceMode=value)
    assert attributes["service_mode"] is active
    assert attributes["service_mode_until"] == until


def test_a_countdown_keeps_the_end(vienna, freezer):
    alarm = _alarm()
    freezer.move_to("2026-01-15 07:00:00")
    end = _event(alarm, timeServiceMode=90.0)["service_mode_until"]
    freezer.move_to("2026-01-15 07:00:11")
    assert _event(alarm, timeServiceMode=80.0)["service_mode_until"] == end
    # Another duration, then the end.
    assert _event(alarm, timeServiceMode=600.0)["service_mode_until"] == "2026-01-15T08:10:11+01:00"
    assert _event(alarm, timeServiceMode=0.0)["service_mode_until"] is None


@pytest.mark.parametrize("language", ["en", "de", "cs"])
def test_attributes_and_levels_are_translated(language):
    """The structure file of the other tests does not have all the states."""
    path = Path(__file__).parent.parent / f"custom_components/loxone/translations/{language}.json"
    entity = json.loads(path.read_text(encoding="utf-8"))["entity"]["binary_sensor"]["smoke_alarm"]
    texts = entity["state_attributes"]
    assert set(_alarm().extra_state_attributes) <= texts.keys()
    assert set(texts["next_alarm_level"]["state"]) == set(SMOKE_ALARM_NEXT_LEVELS.values())


async def _call(hass, action, uuid=SMOKE, **data):
    entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", "loxone", uuid)
    await hass.services.async_call("loxone", action, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("action", "data", "command"),
    [
        ("smoke_alarm_acknowledge", {}, "confirm"),
        ("smoke_alarm_mute", {}, "mute"),
        ("smoke_alarm_start_service_mode", {"duration": {"hours": 1, "minutes": 30}}, "servicemode/5400"),
        ("smoke_alarm_start_service_mode", {"duration": 60}, "servicemode/60"),
        ("smoke_alarm_start_service_mode", {"duration": "23:59:00"}, "servicemode/86340"),
        ("smoke_alarm_stop_service_mode", {}, "servicemode/0"),
        ("smoke_alarm_start_test", {}, "startDrill"),
    ],
)
async def test_actions(hass, mock_connection, mock_entry, setup_loxone_entry, action, data, command):
    await setup_loxone_entry(mock_entry)
    await _call(hass, action, **data)
    assert mock_connection.sent == [{"uuid": SMOKE, "value": command, "code": None}]


@pytest.mark.parametrize("data", [{}, {"duration": 0}, {"duration": 1}, {"duration": 59}, {"duration": 86341}])
async def test_service_mode_needs_a_valid_duration(hass, mock_connection, mock_entry, setup_loxone_entry, data):
    """1 would be a service mode without end."""
    await setup_loxone_entry(mock_entry)
    with pytest.raises(vol.Invalid):
        await _call(hass, "smoke_alarm_start_service_mode", **data)
    assert mock_connection.sent == []


@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("smoke_alarm_acknowledge", {}),
        ("smoke_alarm_mute", {}),
        ("smoke_alarm_start_service_mode", {"duration": 60}),
        ("smoke_alarm_stop_service_mode", {}),
        ("smoke_alarm_start_test", {}),
    ],
)
async def test_actions_reject_other_sensors(hass, mock_connection, mock_entry, setup_loxone_entry, action, data):
    await setup_loxone_entry(mock_entry)
    with pytest.raises(ServiceValidationError, match="not a Loxone fire/water alarm"):
        await _call(hass, action, PRESENCE, **data)
    assert mock_connection.sent == []
