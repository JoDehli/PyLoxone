"""EnergyManager2 against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ee000000-0000-0000-ffff000000000002"
STATES = ["Gpwr", "Spwr", "Ppwr", "Ssoc", "MinSoc", "MaxSpwr", "loads"]


async def test_states_and_settings():
    control = make_control("EnergyManager2", UUID, STATES, details={"HasSsoc": True, "HasSpwr": True})
    sensors = build(Platform.SENSOR, control).by_key()
    numbers = build(Platform.NUMBER, control)
    await push([*sensors.values(), *numbers], Gpwr=-2.1, Spwr=1.5, Ppwr=4, Ssoc=55, MinSoc=20, MaxSpwr=5,
               loads='[{"name": "Heat pump", "active": true, "pwr": 2}, {"name": "Boiler", "active": false}]')
    assert sensors["grid-power"].native_value == -2.1
    assert sensors["storage-soc"].native_value == 55
    assert sensors["loads"].native_value == 1
    assert sensors["loads"].extra_state_attributes["loads"][0]["name"] == "Heat pump"
    assert "min-soc" not in sensors
    by_key = numbers.by_key()
    assert by_key["min-soc"].native_value == 20
    await by_key["min-soc"].async_set_native_value(30)
    await by_key["max-storage-power"].async_set_native_value(3.5)
    assert numbers.sent == ["setMinSoc/30", "setMaxSpwr/3.5"]


def test_locked_parameters_are_sensors_and_missing_storage_is_hidden():
    control = make_control("EnergyManager2", UUID, STATES,
                           details={"MinSocLocked": True, "MaxSpwrLocked": True, "HasSsoc": False, "HasSpwr": False})
    sensors = build(Platform.SENSOR, control).by_key()
    assert {"min-soc", "max-storage-power"} <= set(sensors)
    assert "storage-soc" not in sensors and "storage-power" not in sensors
    assert build(Platform.NUMBER, control) == []


async def test_manage():
    buttons = build(Platform.BUTTON, make_control("EnergyManager2", UUID, STATES))
    await buttons[0].async_press()
    assert buttons.sent == ["manage"]
