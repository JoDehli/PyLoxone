"""An ``InfoOnlyAnalog`` control without a ``details`` block must not break
the sensor platform (issue #614)."""

from __future__ import annotations

import pytest

from custom_components.loxone.sensor import LoxoneSensor


@pytest.mark.parametrize("extra", [{}, {"details": {}}, {"details": None}])
def test_sensor_without_format(extra):
    sensor = LoxoneSensor(
        name="Outside", uuidAction="uuid-1", type="analog", room="Garden", **extra
    )

    assert sensor._format is None
    assert sensor.native_unit_of_measurement in (None, "")


def test_sensor_with_format():
    sensor = LoxoneSensor(
        name="Outside",
        uuidAction="uuid-2",
        type="analog",
        room="Garden",
        details={"format": "%.1f°C"},
    )

    assert sensor._format == "%.1f"
    assert sensor.native_unit_of_measurement == "°C"
    assert sensor.suggested_display_precision == 1
