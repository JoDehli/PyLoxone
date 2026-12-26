"""Pulse at (PulseAt), structure file 17.3 "PulseAt".

States: ``isActive`` (output Q), ``startTime`` (seconds since midnight),
``oneTimePulseDate`` (seconds since 2009 for a one-time pulse, else 0),
``pulseDuration`` (s), ``type``. Details: ``pulseDurationLocked``.
Commands used: ``pulse``, ``setPulseDuration/{s}`` (unless locked by logic).

Not exposed: ``setTime``, ``setOneTimePulse`` and ``setType`` (the spec
refers to types "available in the control details" but lists none).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTime

from .spec import BinarySpec, ButtonSpec, NumberSpec, SensorSpec, integer, loxone_time, spec_controls


def clock_time(value: Any) -> str | None:
    """Seconds since midnight as ``HH:MM`` (``HH:MM:SS`` when there are seconds)."""
    seconds = integer(value)
    if seconds is None or not 0 <= seconds < 86400:
        return None
    text = f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"
    return f"{text}:{seconds % 60:02d}" if seconds % 60 else text


CONTROLS = spec_controls(
    ("PulseAt",),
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
        NumberSpec(key="pulse-duration", state="pulseDuration", name="Pulse duration",
                   command="setPulseDuration/{value}", min=0, max=86400, step=1, unit=UnitOfTime.SECONDS,
                   device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=lambda c: not (c.get("details") or {}).get("pulseDurationLocked")),
    ),
    buttons=(ButtonSpec(key="pulse", command="pulse", name="Pulse", icon="mdi:gesture-tap-button"),),
)
