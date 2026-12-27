"""Fronius (energy monitor) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ee000000-0000-0000-ffff000000000004"
STATES = ["prodCurr", "prodCurrDay", "prodTotal", "gridCurr", "batteryCurr", "stateOfCharge", "earningsDay",
          "generatorType", "online"]
CONTROL = make_control("Fronius", UUID, STATES, name="PV")


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    # only the states the control has
    assert "consumption-power" not in sensors and "production-power" in sensors
    await push([*sensors.values(), *binary.values()], prodCurr=5.1, prodTotal=12000, gridCurr=-3.2,
               stateOfCharge=90, generatorType=2, online=0)
    assert sensors["production-power"].native_value == 5.1
    assert sensors["grid-power"].native_value == -3.2
    assert sensors["battery-soc"].native_value == 90
    assert sensors["generator-type"].native_value == "kostal"
    assert binary["online"].is_on is True
    await push(list(binary.values()), online=1)
    assert binary["online"].is_on is False
