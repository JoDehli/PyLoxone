"""The automatic sensor groups (Gen 1 Miniservers) match the device_type the
sensors report."""

import pytest
from homeassistant.const import Platform

from custom_components.loxone import ANALOG_SENSOR_DEVICE_TYPES, DIGITAL_SENSOR_DEVICE_TYPES
from custom_components.loxone.controls import SetupContext, build_control_entities


def _build(platform, control_type, states, details=None):
    uuid = f"lg000000-0000-0000-ffff-{control_type.lower()}"
    control = {"name": control_type, "type": control_type, "uuidAction": uuid, "room": "", "cat": "",
               "details": details or {}, "states": {k: f"{uuid}-{k}" for k in states}}
    ctx = SetupContext(None, None, None, {"controls": {uuid: control}, "rooms": {}, "cats": {}}, None)
    return build_control_entities(platform, ctx)


def test_analog_sensors_land_in_the_analog_group():
    (sensor,) = _build(Platform.SENSOR, "InfoOnlyAnalog", ["value"], {"format": "%.1f°C"})
    assert sensor.extra_state_attributes["device_type"] in ANALOG_SENSOR_DEVICE_TYPES
    meters = _build(Platform.SENSOR, "Meter", ["actual", "total"], {"actualFormat": "%.1fkW", "totalFormat": "%.1fkWh"})
    assert meters and all(m.extra_state_attributes["device_type"] in ANALOG_SENSOR_DEVICE_TYPES for m in meters)


@pytest.mark.parametrize(("control_type", "states"), [
    ("InfoOnlyDigital", ["active"]), ("PresenceDetector", ["active"]), ("SmokeAlarm", ["level"]),
])
def test_binary_sensors_land_in_the_digital_group(control_type, states):
    (sensor,) = _build(Platform.BINARY_SENSOR, control_type, states)
    assert sensor.extra_state_attributes["device_type"] in DIGITAL_SENSOR_DEVICE_TYPES
