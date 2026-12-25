"""AAL smart alarm (AalSmartAlarm), structure file 17.3 "AalSmartAlarm".

States: ``alarmLevel`` (0 none, 1 immediate, 2 delayed), ``alarmCause``,
``isLocked`` (reset active), ``isLeaveActive``, ``disableEndTime``.
Commands: ``confirm``, ``disable/{seconds}`` (0 enables again), ``startDrill``.

The spec gives no unit for ``disableEndTime``; it is read as seconds since
2009, like the other end times of this structure file except AalEmergency.
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory

from .spec import BinarySpec, ButtonSpec, SensorSpec, integer, loxone_time, mapped, spec_controls, text

LEVEL = {0: "none", 1: "immediate", 2: "delayed"}

CONTROLS = spec_controls(
    ("AalSmartAlarm",),
    sensors=(
        SensorSpec(key="", state="alarmLevel", name="", device_class=SensorDeviceClass.ENUM,
                   options=tuple(LEVEL.values()), value=mapped(LEVEL), icon="mdi:alarm-light"),
        SensorSpec(key="alarm-cause", state="alarmCause", name="Alarm cause", value=text),
        SensorSpec(key="disable-end-time", state="disableEndTime", name="Disabled until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time),
    ),
    binary_sensors=(
        BinarySpec(key="alarm", state="alarmLevel", name="Alarm", device_class=BinarySensorDeviceClass.SAFETY,
                   is_on=lambda v: None if integer(v) is None else integer(v) > 0),
        BinarySpec(key="locked", state="isLocked", name="Reset active", category=EntityCategory.DIAGNOSTIC),
        BinarySpec(key="leave", state="isLeaveActive", name="Leave active", icon="mdi:home-export-outline"),
    ),
    buttons=(
        ButtonSpec(key="confirm", command="confirm", name="Confirm alarm", icon="mdi:check"),
        ButtonSpec(key="drill", command="startDrill", name="Start drill", icon="mdi:bell-ring-outline"),
        ButtonSpec(key="enable", command="disable/0", name="Enable", icon="mdi:play"),
    ),
)
