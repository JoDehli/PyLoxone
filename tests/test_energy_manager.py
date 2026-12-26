"""EnergyManager (Gen. 1) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ee000000-0000-0000-ffff000000000001"
CONTROL = make_control(
    "EnergyManager", UUID, ["currentPower", "currentBat", "loads"],
    details={"loads": [{"id": 0, "name": "Boiler", "minOnTime": 600}, {"id": 1, "name": "", "minOnTime": 0}]},
)
LOADS = '[{"id": 0, "isActive": true, "isPermanentOn": false}, {"id": 1, "isActive": false, "isPermanentOn": true}]'


async def test_sensors_and_loads():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    switches = build(Platform.SWITCH, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *switches.values(), *binary.values()], currentPower=3.2, currentBat=80, loads=LOADS)
    assert sensors["current-power"].native_value == 3.2
    assert switches["load-0"].is_on is False
    assert switches["load-1"].is_on is True
    assert switches["load-1"].name == "EnergyManager Load 2"
    assert binary["load-0-active"].is_on is True
    assert binary["load-1-active"].is_on is False


async def test_commands():
    switches = build(Platform.SWITCH, CONTROL)
    await switches[0].async_turn_on()
    await switches[1].async_turn_off()
    buttons = build(Platform.BUTTON, CONTROL)
    assert len(buttons) == 1  # only the load with a minimum on time
    await buttons[0].async_press()
    assert switches.sent == ["turnOn/0", "turnOff/1"]
    assert buttons.sent == ["trigger/0"]


def test_without_loads_state_no_load_entities():
    control = make_control("EnergyManager", UUID, ["actual"], details=CONTROL["details"])
    assert build(Platform.SWITCH, control) == []
    assert build(Platform.SENSOR, control) == []
