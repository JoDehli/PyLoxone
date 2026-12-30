"""#614: a sensor control without a "details" block must not break setup."""

from __future__ import annotations

import pytest

from custom_components.loxone.sensor import LoxoneSensor


@pytest.mark.parametrize("extra", [{}, {"details": {}}, {"details": None}])
def test_sensor_without_format(extra):
    sensor = LoxoneSensor(
        name="Plain", uuidAction="uuid-1", type="analog", room="", cat="", **extra
    )
    assert sensor._format is None
    assert sensor.native_unit_of_measurement is None


def test_sensor_with_format_unchanged():
    sensor = LoxoneSensor(
        name="Temp", uuidAction="uuid-2", type="analog", room="", details={"format": "%.1f°C"}
    )
    assert sensor.native_unit_of_measurement == "°C"
    assert sensor.suggested_display_precision == 1


@pytest.mark.parametrize("unit", ["Lx", "lx", "lux"])
def test_illuminance_unit_is_the_one_home_assistant_takes(unit):
    sensor = LoxoneSensor(
        name="Light", uuidAction=f"uuid-{unit}", type="analog", room="", details={"format": f"%.0f {unit}"}
    )
    assert sensor.device_class == "illuminance"
    assert sensor.native_unit_of_measurement == "lx"
