"""Fire / water alarm (SmokeAlarm), structure file 17.3 "SmokeAlarm".

The binary sensor (on from the pre-alarm on, device class from
``details.availableAlarms``, see binary_sensor.py) keeps its place. On the
same device:

- sensors Alarm level (``level``: none, pre alarm, main alarm), Alarm cause
  (``alarmCause`` bits: smoke, water, temperature, arc fault), Next alarm
  level (``nextLevel``: silent, acoustic, optical, internal, external,
  remote), Next level delay / Next level delay total (``nextLevelDelay``,
  counting up, and ``nextLevelDelayTotal``, seconds), Alarm started
  (``startTime``), Service mode remaining (``timeServiceMode`` seconds;
  99999 is without end: no value, attribute ``unlimited``);
- binary sensors Acoustic alarm (``acousticAlarm``), Test alarm
  (``testAlarm``), Alarm signals off (``areAlarmSignalsOff``, since 10.3);
- switch Service mode (``servicemode/1``: without end, ``servicemode/0``);
- buttons Mute (``mute``), Acknowledge (``confirm``), Start test alarm
  (``startDrill``, since 10.3).

``sensors`` is deprecated (a sub-control has them) and not shown.
"""

from __future__ import annotations

import datetime
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform, UnitOfTime
from homeassistant.util import dt as dt_util

from .base import SetupContext
from .spec import BinarySpec, ButtonSpec, SensorSpec, SwitchSpec, loxone_time, mapped, number, spec_controls

LEVELS = {0: "none", 1: "pre_alarm", 2: "main_alarm"}
NEXT_LEVELS = {0: "none", 1: "silent", 2: "acoustic", 3: "optical", 4: "internal", 5: "external", 6: "remote"}
CAUSES = ((0x01, "smoke"), (0x02, "water"), (0x04, "temperature"), (0x08, "arc_fault"))
SERVICE_MODE_UNLIMITED = 99999


def alarm_causes(value: Any) -> str | None:
    bits = number(value)
    if bits is None:
        return None
    names = [name for bit, name in CAUSES if int(bits) & bit]
    return ", ".join(names) if names else "none"


def alarm_time(value: Any) -> datetime.datetime | None:
    """``startTime``: seconds since 2009 (as most Loxone times) or a date text."""
    if isinstance(value, str) and not value.strip().replace(".", "", 1).isdigit():
        parsed = dt_util.parse_datetime(value.strip())
        if parsed is None:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt_util.get_default_time_zone())
    return loxone_time(value)


def service_seconds(value: Any) -> float | None:
    seconds = number(value)
    if seconds is None or seconds >= SERVICE_MODE_UNLIMITED:
        return None
    return max(seconds, 0)


def _service_attributes(value: Any, control: dict) -> dict:
    seconds = number(value)
    return {"unlimited": seconds is not None and seconds >= SERVICE_MODE_UNLIMITED}


def _seconds(key: str, state: str, name: str, **extra) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.DURATION,
                      unit=UnitOfTime.SECONDS, **extra)


_DIAG = {"category": EntityCategory.DIAGNOSTIC}


def _smoke(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    return [LoxoneDigitalSensor({**control, "type": "smoke", "model": control.get("type")})]


CONTROLS = spec_controls(
    ("SmokeAlarm",),
    extra={Platform.BINARY_SENSOR: _smoke},
    sensors=(
        SensorSpec(key="level", state="level", name="Alarm level", device_class=SensorDeviceClass.ENUM,
                   options=tuple(LEVELS.values()), value=mapped(LEVELS), icon="mdi:fire-alert"),
        SensorSpec(key="cause", state="alarmCause", name="Alarm cause", value=alarm_causes, icon="mdi:alert"),
        SensorSpec(key="next-level", state="nextLevel", name="Next alarm level", device_class=SensorDeviceClass.ENUM,
                   options=tuple(NEXT_LEVELS.values()), value=mapped(NEXT_LEVELS), icon="mdi:stairs-up", **_DIAG),
        _seconds("next-level-delay", "nextLevelDelay", "Next level delay", **_DIAG),
        _seconds("next-level-delay-total", "nextLevelDelayTotal", "Next level delay total", **_DIAG),
        SensorSpec(key="start-time", state="startTime", name="Alarm started", device_class=SensorDeviceClass.TIMESTAMP,
                   value=alarm_time),
        _seconds("service-mode-remaining", "timeServiceMode", "Service mode remaining", value=service_seconds,
                 attributes=_service_attributes, icon="mdi:wrench-clock", **_DIAG),
    ),
    binary_sensors=(
        BinarySpec(key="acoustic-alarm", state="acousticAlarm", name="Acoustic alarm",
                   device_class=BinarySensorDeviceClass.SOUND),
        BinarySpec(key="test-alarm", state="testAlarm", name="Test alarm", device_class=BinarySensorDeviceClass.RUNNING),
        BinarySpec(key="signals-off", state="areAlarmSignalsOff", name="Alarm signals off", icon="mdi:bell-off", **_DIAG),
    ),
    switches=(
        SwitchSpec(key="service-mode", state="timeServiceMode", name="Service mode", on="servicemode/1",
                   off="servicemode/0", is_on=lambda v: None if number(v) is None else number(v) > 0,
                   icon="mdi:wrench", category=EntityCategory.CONFIG),
    ),
    buttons=(
        ButtonSpec(key="mute", command="mute", name="Mute", icon="mdi:volume-off"),
        ButtonSpec(key="confirm", command="confirm", name="Acknowledge", icon="mdi:check-circle"),
        ButtonSpec(key="start-drill", command="startDrill", name="Start test alarm", icon="mdi:fire-alert",
                   category=EntityCategory.CONFIG),
    ),
)
