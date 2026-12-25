"""The structure file's example formats "%.3 kW" / "%.3 kWh" (precision,
no conversion letter) give the unit and device class like "%.3f kW"."""

import pytest
from homeassistant.components.sensor import SensorDeviceClass

from custom_components.loxone.const import normalize_lox_format
from custom_components.loxone.helpers import clean_unit
from custom_components.loxone.sensor import LoxoneSensor


@pytest.mark.parametrize(("fmt", "expected"), [
    ("%.3 kW", "%.3f kW"), ("%.3 kWh", "%.3f kWh"), ("%.1", "%.1f"),
    # unchanged
    ("%.3f kW", "%.3f kW"), ("%.0f%", "%.0f%"), ("%.0f%%", "%.0f%%"), ("%d W", "%d W"), ("50%", "50%"), ("", ""),
])
def test_normalize(fmt, expected):
    assert normalize_lox_format(fmt) == expected


@pytest.mark.parametrize(("fmt", "unit", "device_class"), [
    ("%.3 kW", "kW", SensorDeviceClass.POWER), ("%.3 kWh", "kWh", SensorDeviceClass.ENERGY),
])
def test_spec_example_formats(fmt, unit, device_class):
    assert clean_unit(fmt) == unit
    sensor = LoxoneSensor(name="Meter", uuidAction=f"fc-{fmt}", room="", cat="", details={"format": fmt},
                          states={}, type="analog")
    assert sensor.native_unit_of_measurement == unit
    assert sensor.device_class == device_class
    assert sensor._format == "%.3f"
    assert sensor.suggested_display_precision == 3
