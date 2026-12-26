"""Pulse at (PulseAt), structure file 17.3 "PulseAt".

States: ``isActive`` (output Q), ``startTime`` (seconds since midnight),
``oneTimePulseDate`` (seconds since 2009 for a one-time pulse, else 0),
``pulseDuration`` (s), ``type``. Details: ``pulseDurationLocked``.
Commands used: ``pulse``, ``setPulseDuration/{s}`` (unless locked by logic),
``setTime/{seconds since midnight}`` (the time entity "Start time"),
``setOneTimePulse/{seconds since 2009}`` (the date and time entity
"One-time pulse"; the button "Pulse daily" sends 0: the pulse recurs every
day) and ``setType/{type-id}`` (the number "Type": the spec refers to types
"available in the control details" but lists none, so it takes the id).
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.components.datetime import DateTimeEntity
from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory, Platform, UnitOfTime
from homeassistant.exceptions import ServiceValidationError

from .base import ControlEntity, SetupContext
from .spec import (LOXONE_EPOCH, BinarySpec, ButtonSpec, NumberSpec, SensorSpec, integer, loxone_time,
                   spec_controls)


def clock_time(value: Any) -> str | None:
    """Seconds since midnight as ``HH:MM`` (``HH:MM:SS`` when there are seconds)."""
    seconds = integer(value)
    if seconds is None or not 0 <= seconds < 86400:
        return None
    text = f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"
    return f"{text}:{seconds % 60:02d}" if seconds % 60 else text


class _PulseAtEntity(ControlEntity):
    def __init__(self, control: dict, *, key: str, state: str, name: str, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        self._uuid = (control.get("states") or {}).get(state)
        self._attr_entity_category = EntityCategory.CONFIG
        self._attr_native_value = None

    async def event_handler(self, e) -> None:
        if self._uuid in e.data:
            self._attr_native_value = self._convert(e.data[self._uuid])
            self.async_write_ha_state()

    def _convert(self, raw: Any) -> Any:
        raise NotImplementedError


class PulseStartTime(_PulseAtEntity, TimeEntity):
    """``startTime`` (seconds since midnight), ``setTime/{seconds}``."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="start-time-set", state="startTime", name="Start time",
                         icon="mdi:clock-edit-outline")

    def _convert(self, raw: Any) -> dt.time | None:
        seconds = integer(raw)
        if seconds is None or not 0 <= seconds < 86400:
            return None
        return dt.time(seconds // 3600, seconds % 3600 // 60, seconds % 60)

    async def async_set_value(self, value: dt.time) -> None:
        self.send(f"setTime/{value.hour * 3600 + value.minute * 60 + value.second}")


class PulseOneTime(_PulseAtEntity, DateTimeEntity):
    """``oneTimePulseDate`` (seconds since 2009, 0 = daily), ``setOneTimePulse/{seconds}``."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="one-time-pulse-set", state="oneTimePulseDate", name="One-time pulse",
                         icon="mdi:calendar-clock")

    def _convert(self, raw: Any) -> dt.datetime | None:
        return loxone_time(raw)

    async def async_set_value(self, value: dt.datetime) -> None:
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.UTC)
        seconds = int((value - LOXONE_EPOCH).total_seconds())
        if value <= dt.datetime.now(dt.UTC):
            raise ServiceValidationError("The one-time pulse must be in the future")
        self.send(f"setOneTimePulse/{seconds}")


def _has(state: str):
    return lambda control: bool((control.get("states") or {}).get(state))


def _time(control: dict, ctx: SetupContext) -> list:
    return [PulseStartTime(control)] if _has("startTime")(control) else []


def _datetime(control: dict, ctx: SetupContext) -> list:
    return [PulseOneTime(control)] if _has("oneTimePulseDate")(control) else []


CONTROLS = spec_controls(
    ("PulseAt",),
    extra={Platform.TIME: _time, Platform.DATETIME: _datetime},
    binary_sensors=(BinarySpec(key="", state="isActive", name="", icon="mdi:pulse"),),
    sensors=(
        SensorSpec(key="start-time", state="startTime", name="Start time", value=clock_time, icon="mdi:clock-outline"),
        SensorSpec(key="one-time-pulse", state="oneTimePulseDate", name="One-time pulse",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time),
        SensorSpec(key="type", state="type", name="Type", value=integer, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="pulse-duration", state="pulseDuration", name="Pulse duration",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS,
                   when=lambda c: bool((c.get("details") or {}).get("pulseDurationLocked"))),
    ),
    numbers=(
        NumberSpec(key="type", state="type", name="Type", command="setType/{value}", min=0, max=99, step=1,
                   mode=NumberMode.BOX, category=EntityCategory.CONFIG, icon="mdi:shape-outline"),
        NumberSpec(key="pulse-duration", state="pulseDuration", name="Pulse duration",
                   command="setPulseDuration/{value}", min=0, max=86400, step=1, unit=UnitOfTime.SECONDS,
                   device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=lambda c: not (c.get("details") or {}).get("pulseDurationLocked")),
    ),
    buttons=(
        ButtonSpec(key="pulse", command="pulse", name="Pulse", icon="mdi:gesture-tap-button"),
        ButtonSpec(key="pulse-daily", command="setOneTimePulse/0", name="Pulse daily", state="oneTimePulseDate",
                   icon="mdi:calendar-refresh", category=EntityCategory.CONFIG),
    ),
)
