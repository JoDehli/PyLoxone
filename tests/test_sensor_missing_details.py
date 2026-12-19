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
