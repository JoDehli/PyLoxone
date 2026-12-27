"""Maintenance counter (Hourcounter), structure file 17.3 "Hourcounter".

States (all times in seconds): ``total``, ``remaining`` (0 when due),
``lastActivation`` (timestamp), ``overdue``, ``maintenanceInterval``,
``stateUnit`` (the unit the app shows; the diagnostic sensor "Display unit":
seconds, minutes, hours, days), ``active``, ``overdueSince``.
Commands: ``reset`` (remaining back to the interval, overdue cleared),
``resetAll`` (also total and last activation).

``lastActivation`` is "the timestamp (in seconds)"; it is read as seconds
since 2009 like the other Loxone timestamps (unverified).
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime

from .spec import BinarySpec, ButtonSpec, SensorSpec, loxone_time, mapped, spec_controls

STATE_UNITS = {0: "seconds", 1: "minutes", 2: "hours", 3: "days"}


def _duration(key, state, name, **kw):
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.DURATION,
                      unit=UnitOfTime.SECONDS, **kw)


CONTROLS = spec_controls(
    ("Hourcounter",),
    sensors=(
        _duration("", "total", "", state_class=SensorStateClass.TOTAL_INCREASING, icon="mdi:timer-sand"),
        _duration("remaining", "remaining", "Remaining until maintenance"),
        _duration("overdue-since", "overdueSince", "Overdue since"),
        _duration("interval", "maintenanceInterval", "Maintenance interval", category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="last-activation", state="lastActivation", name="Last activation",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time),
        SensorSpec(key="state-unit", state="stateUnit", name="Display unit", device_class=SensorDeviceClass.ENUM,
                   options=tuple(STATE_UNITS.values()), value=mapped(STATE_UNITS), icon="mdi:ruler",
                   category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="active", state="active", name="Active", device_class=BinarySensorDeviceClass.RUNNING),
        BinarySpec(key="overdue", state="overdue", name="Maintenance due", device_class=BinarySensorDeviceClass.PROBLEM),
    ),
    buttons=(
        ButtonSpec(key="reset", command="reset", name="Reset maintenance", icon="mdi:wrench-check"),
        ButtonSpec(key="reset-all", command="resetAll", name="Reset all", icon="mdi:restore",
                   category=EntityCategory.CONFIG),
    ),
)
