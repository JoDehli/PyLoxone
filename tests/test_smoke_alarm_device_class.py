"""SmokeAlarm ("Fire/water alarm") gets the device class of what it monitors
(structure file 17.3, details availableAlarms)."""

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import Platform

from custom_components.loxone.binary_sensor import smoke_alarm_device_class
from custom_components.loxone.controls import SetupContext, build_control_entities


@pytest.mark.parametrize(("available", "device_class"), [
    (None, BinarySensorDeviceClass.SMOKE),
    (0x01, BinarySensorDeviceClass.SMOKE),
    (0x02, BinarySensorDeviceClass.MOISTURE),
    (0x04, BinarySensorDeviceClass.HEAT),
    (0x08, BinarySensorDeviceClass.SAFETY),
    (0x03, BinarySensorDeviceClass.SAFETY),
    ("bad", BinarySensorDeviceClass.SMOKE),
])
def test_device_class_from_available_alarms(available, device_class):
    details = {} if available is None else {"availableAlarms": available}
    assert smoke_alarm_device_class(details) == device_class


def test_water_alarm_block_is_a_moisture_sensor():
    control = {"name": "Basement water", "type": "SmokeAlarm", "uuidAction": "sa000000-0000-0000-ffff000000000001",
               "room": "", "cat": "", "details": {"availableAlarms": 2}, "states": {"level": "s-level"}}
    ctx = SetupContext(None, None, None, {"controls": {control["uuidAction"]: control}, "rooms": {}, "cats": {}}, None)
    (sensor,) = build_control_entities(Platform.BINARY_SENSOR, ctx)
    assert sensor.device_class == BinarySensorDeviceClass.MOISTURE
