"""An illuminance sensor reports "lx", the only unit Home Assistant accepts
for that device class, whatever Loxone spelling the format uses."""

import pytest
from homeassistant.components.sensor import DEVICE_CLASS_UNITS, SensorDeviceClass

from custom_components.loxone.sensor import LoxoneSensor


@pytest.mark.parametrize("fmt", ["%.0fLx", "%.0f lx", "%.0flux", "%.0f Lux", "%.0fLX"])
def test_illuminance_unit_is_lx(fmt):
    sensor = LoxoneSensor(name="Brightness", uuidAction=f"u-{fmt}", room="", cat="", details={"format": fmt},
                          states={}, type="analog")
    assert sensor.device_class == SensorDeviceClass.ILLUMINANCE
    assert sensor.native_unit_of_measurement == "lx"
    assert sensor.native_unit_of_measurement in DEVICE_CLASS_UNITS[SensorDeviceClass.ILLUMINANCE]
