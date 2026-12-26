"""SolarPumpController against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "sp000000-0000-0000-ffff000000000001"
CONTROL = make_control(
    "SolarPumpController", UUID,
    ["bufferTemp0", "bufferState0", "bufferTemp1", "bufferState1", "collectorTemp", "logicOverride", "heatOverload"],
    details={"buffers": [{"name": "Hot water"}, {"name": ""}]}, name="Solar",
)


async def test_buffers_and_collector():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    assert set(sensors) == {"collector", "buffer-0-temp", "buffer-0-state", "buffer-1-temp", "buffer-1-state"}
    assert sensors["buffer-0-temp"].name == "Solar Hot water temperature"
    assert sensors["buffer-1-state"].name == "Solar Buffer 2 state"
    await push([*sensors.values(), *binary.values()], bufferTemp0=58.5, bufferState0=1, collectorTemp=81,
               heatOverload=0, logicOverride=1)
    assert sensors["buffer-0-temp"].native_value == 58.5
    assert sensors["buffer-0-state"].native_value == "heating"
    assert binary["heat-overload"].is_on is False
    assert binary["logic-override"].is_on is True
