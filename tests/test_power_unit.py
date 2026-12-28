"""PowerUnit against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "pu000000-0000-0000-ffff000000000001"
STATES = ["outputPower", "CP1", "CP2", "CP3", "fuse", "supplyTimeRemaining", "batteryStateOfCharge", "deviceInfo"]
CONTROL = make_control("PowerUnit", UUID, STATES, details={"Outputs": ["East (1)", "", "West (3)"]}, name="UPS")


async def test_outputs_and_flags():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    assert {"output-1", "output-3"} <= set(sensors) and "output-2" not in sensors
    assert sensors["output-3"].name == "UPS West (3)"
    await push([*sensors.values(), *binary.values()], outputPower=1.2, CP3=0.4, fuse=0b100,
               batteryStateOfCharge=95, deviceInfo=0b1000000001, supplyTimeRemaining=0)
    assert sensors[""].native_value == 1.2
    assert sensors["output-3"].native_value == 0.4
    assert sensors["supply-end"].native_value is None
    assert binary["fuse-3"].is_on is True
    assert binary["fuse-1"].is_on is False
    assert binary["backup-mode"].is_on is True
    assert binary["overheating"].is_on is True
    assert binary["overcurrent"].is_on is False


def test_fixture_style_power_unit_without_spec_states_gets_nothing():
    control = make_control("PowerUnit", UUID, ["actual", "total"])
    assert build(Platform.SENSOR, control) == [] and build(Platform.BINARY_SENSOR, control) == []
