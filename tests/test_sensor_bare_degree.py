"""A bare degree sign (%.1f°) is a temperature in the Miniserver's unit."""

from types import SimpleNamespace

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities


def _build(fmt, temp_unit):
    control = {"name": "Outside", "type": "InfoOnlyAnalog", "uuidAction": f"bd-{fmt}-{temp_unit}", "room": "",
               "cat": "", "details": {"format": fmt}, "states": {"value": f"bd-{fmt}-{temp_unit}"}}
    ctx = SetupContext(None, None, SimpleNamespace(temp_unit=temp_unit),
                       {"controls": {control["uuidAction"]: control}, "rooms": {}, "cats": {}}, None)
    (sensor,) = build_control_entities(Platform.SENSOR, ctx)
    return sensor


@pytest.mark.parametrize(("fmt", "temp_unit", "unit"), [
    ("%.1f°", 0, "°C"), ("%.1f°", 1, "°F"), ("%.1f °", None, "°C"), ("%.1f°F", 0, "°F"), ("%.1f°C", 1, "°C"),
])
def test_bare_degree_is_a_temperature(fmt, temp_unit, unit):
    sensor = _build(fmt, temp_unit)
    assert sensor.device_class == SensorDeviceClass.TEMPERATURE
    assert sensor.native_unit_of_measurement == unit
