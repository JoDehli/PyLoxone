"""Alarm sequence (AlarmChain), structure file 17.3 "AlarmChain".

States: ``activeAlarmType`` (bitmap: 1 acknowledged, 2 alarm (input A),
4 urgent alarm (AU), 8 EMS alarm (AEs); 0 inactive), ``nextAlarmLevelAt``
(seconds since 2009, null without a next level), ``activeAlarmText`` (JSON
array of up to two texts, may be empty at startup), ``nextAlarmText``,
``iterationCount``. Command: ``quit``.

Its Tracker sub-control is built by the Tracker definition (controls/tracker.py).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

from .spec import BinarySpec, ButtonSpec, SensorSpec, integer, json_value, loxone_time, spec_controls, text


def _bit(mask: int):
    def is_on(value: Any) -> bool | None:
        bits = integer(value)
        return None if bits is None else bool(bits & mask)

    return is_on


def _alarm_texts(value: Any) -> str | None:
    decoded = json_value(value)
    if isinstance(decoded, list):
        return ", ".join(str(t) for t in decoded if t not in (None, ""))[:255] or None
    return text(value) or None


CONTROLS = spec_controls(
    ("AlarmChain",),
    sensors=(
        SensorSpec(key="active-alarm", state="activeAlarmText", name="Active alarm", value=_alarm_texts,
                   icon="mdi:alarm-light"),
        SensorSpec(key="next-alarm", state="nextAlarmText", name="Next alarm", value=_alarm_texts),
        SensorSpec(key="next-level-at", state="nextAlarmLevelAt", name="Next level at",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time),
        SensorSpec(key="iterations", state="iterationCount", name="Iterations",
                   state_class=SensorStateClass.MEASUREMENT, value=integer, icon="mdi:counter"),
    ),
    binary_sensors=(
        BinarySpec(key="", state="activeAlarmType", name="", device_class=BinarySensorDeviceClass.SAFETY,
                   is_on=_bit(2 | 4 | 8)),
        BinarySpec(key="urgent", state="activeAlarmType", name="Urgent alarm",
                   device_class=BinarySensorDeviceClass.SAFETY, is_on=_bit(4)),
        BinarySpec(key="ems", state="activeAlarmType", name="EMS alarm",
                   device_class=BinarySensorDeviceClass.SAFETY, is_on=_bit(8)),
        BinarySpec(key="acknowledged", state="activeAlarmType", name="Acknowledged", is_on=_bit(1),
                   icon="mdi:check"),
    ),
    buttons=(ButtonSpec(key="quit", command="quit", name="Acknowledge", icon="mdi:alarm-off"),),
)
