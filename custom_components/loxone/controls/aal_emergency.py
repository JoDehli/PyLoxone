"""AAL emergency alarm (AalEmergency), structure file 17.3 "AalEmergency".

States: ``status`` (0 running, 1 alarm triggered, 2 reset input active,
3 disabled by the app), ``disableEndTime`` (unix seconds), ``resetActive``
(text of the active reset input). Commands: ``trigger``, ``quit``,
``disable/{seconds}`` (0 starts the control again).
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory

from .spec import BinarySpec, ButtonSpec, SensorSpec, integer, mapped, spec_controls, text, unix_time

STATUS = {0: "running", 1: "alarm", 2: "reset", 3: "disabled"}

CONTROLS = spec_controls(
    ("AalEmergency",),
    sensors=(
        SensorSpec(key="", state="status", name="", device_class=SensorDeviceClass.ENUM,
                   options=tuple(STATUS.values()), value=mapped(STATUS), icon="mdi:alarm-light"),
        SensorSpec(key="disable-end-time", state="disableEndTime", name="Disabled until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=unix_time),
        SensorSpec(key="reset-active", state="resetActive", name="Reset input", value=text,
                   category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="alarm", state="status", name="Alarm", device_class=BinarySensorDeviceClass.SAFETY,
                   is_on=lambda v: None if integer(v) is None else integer(v) == 1),
    ),
    buttons=(
        ButtonSpec(key="trigger", command="trigger", name="Trigger alarm", icon="mdi:alarm-light"),
        ButtonSpec(key="quit", command="quit", name="Quit alarm", icon="mdi:alarm-off"),
        ButtonSpec(key="enable", command="disable/0", name="Enable", icon="mdi:play"),
    ),
)
