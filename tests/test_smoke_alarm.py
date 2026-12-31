"""Level and causes of the SmokeAlarm control as attributes of its one entity."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.loxone.binary_sensor import LoxoneSmokeAlarm
from custom_components.loxone.controls import basic

LEVEL = "uuid-level"
CAUSE = "uuid-cause"


def _alarm(states: dict | None = None) -> LoxoneSmokeAlarm:
    control = {
        "uuidAction": "uuid-action",
        "name": "Fire alarm",
        "type": "SmokeAlarm",
        "room": "Hall",
        "cat": "Security",
        "states": {"level": LEVEL, "alarmCause": CAUSE} if states is None else states,
        "details": {},
    }
    (alarm,) = basic._smoke(control, None)  # noqa: SLF001
    alarm.writes = 0

    def _write() -> None:
        alarm.writes += 1

    alarm.async_schedule_update_ha_state = _write
    return alarm


def _push(alarm: LoxoneSmokeAlarm, data: dict) -> dict:
    asyncio.run(alarm.event_handler(SimpleNamespace(data=data)))
    return alarm.extra_state_attributes


def test_attributes_are_none_before_the_first_value():
    attrs = _alarm().extra_state_attributes

    assert attrs["alarm_level"] is None
    assert attrs["alarm_causes"] is None


@pytest.mark.parametrize(
    ("value", "level", "is_on"),
    [(0.0, "none", False), (1.0, "pre_alarm", True), (2.0, "main_alarm", True), ("2", "main_alarm", True)],
)
def test_level(value, level, is_on):
    alarm = _alarm()

    assert _push(alarm, {LEVEL: value})["alarm_level"] == level
    assert alarm.is_on is is_on


@pytest.mark.parametrize(
    ("value", "causes"),
    [
        (0.0, []),
        (1.0, ["smoke"]),
        (2.0, ["water"]),
        (4.0, ["temperature"]),
        (8.0, ["arc_fault"]),
        (5.0, ["smoke", "temperature"]),
        ("3", ["smoke", "water"]),
    ],
)
def test_causes(value, causes):
    assert _push(_alarm(), {CAUSE: value})["alarm_causes"] == causes


@pytest.mark.parametrize("value", [None, "", "text", 0.5, float("nan"), float("inf")])
def test_unreadable_values_are_none(value):
    attrs = _push(_alarm(), {LEVEL: value, CAUSE: value})

    assert attrs["alarm_level"] is None
    assert attrs["alarm_causes"] is None


def test_cause_alone_is_written_and_leaves_the_state():
    """The cause can arrive in another event than the level."""
    alarm = _alarm()
    _push(alarm, {LEVEL: 2.0})
    writes = alarm.writes

    _push(alarm, {CAUSE: 2.0})

    assert alarm.writes == writes + 1
    assert alarm.is_on is True


def test_missing_states_leave_the_attributes_out():
    alarm = _alarm(states={})

    attrs = _push(alarm, {"uuid-other": 1.0})

    assert "alarm_level" not in attrs
    assert "alarm_causes" not in attrs
    assert alarm.writes == 0
