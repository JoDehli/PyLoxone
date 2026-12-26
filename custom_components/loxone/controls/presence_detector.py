"""Presence detector (PresenceDetector), structure file 17.3 "PresenceDetector".

The main entity is the binary sensor of ``active`` (device class
``motion``: Detected / Clear; ``presence`` would show Home / Away). The
presence inputs of other blocks (Ventilation, Sauna) are made there and
stay ``presence``.

States used: ``active`` (presence), ``activeSince`` (seconds since 2009:
the sensor "Active since"), ``locked`` (binary sensor "Locked"),
``infoText`` (sensor "Lock reason": why it is locked), ``time`` (the
overrun time in seconds: a number, ``time/{value}``; a sensor when the
logic sets it, ``parameterConnections`` bit 0). Details: ``maxEntries``
(most entries of its tracker, attribute ``max_entries`` of the main
sensor). The tracker (``trackerSubcontrol``) is a Tracker sub-control,
see ``tracker.py``.

Not exposed: ``{value}`` (the virtual input), ``presence/{value}`` and
``deactivate/{value}`` (presence on or off for a duration).
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import SetupContext
from .spec import BinarySpec, NumberSpec, SensorSpec, integer, loxone_time, spec_controls, text

# parameterConnections bit 0: the overrun time is set by the logic.
TIME_BY_LOGIC = 0x01
MAX_OVERRUN = 24 * 3600


def _time_by_logic(control: dict) -> bool:
    return bool((integer((control.get("details") or {}).get("parameterConnections")) or 0) & TIME_BY_LOGIC)


def _presence(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    # Motion (Detected / Clear): the device class presence would show Home / Away.
    sensor = LoxoneDigitalSensor(
        {**control, "type": "presence", "model": control.get("type"), "device_class": "motion"})
    max_entries = (control.get("details") or {}).get("maxEntries")
    if max_entries is not None:
        sensor._attr_extra_state_attributes["max_entries"] = max_entries  # noqa: SLF001
    return [sensor]


CONTROLS = spec_controls(
    ("PresenceDetector",),
    extra={Platform.BINARY_SENSOR: _presence},
    sensors=(
        SensorSpec(key="active-since", state="activeSince", name="Active since",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, icon="mdi:motion-sensor"),
        SensorSpec(key="info-text", state="infoText", name="Lock reason", value=text,
                   icon="mdi:information-outline"),
        SensorSpec(key="time", state="time", name="Overrun time", device_class=SensorDeviceClass.DURATION,
                   unit=UnitOfTime.SECONDS, when=_time_by_logic, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="locked", state="locked", name="Locked", icon="mdi:lock"),
    ),
    numbers=(
        NumberSpec(key="time", state="time", name="Overrun time", command="time/{value}", min=0,
                   max=MAX_OVERRUN, step=1, unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION,
                   mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=lambda control: not _time_by_logic(control)),
    ),
)
