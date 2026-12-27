"""Sauna against the structure file 17.3."""

import pytest

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "sa000000-0000-0000-ffff000000000001"
STATES = ["active", "power", "tempActual", "tempBench", "tempTarget", "fan", "drying", "doorClosed", "presence",
          "error", "saunaError", "timer", "timerTotal", "lessWater", "humidityActual", "humidityTarget", "mode"]


@pytest.mark.parametrize("control_type", ["Sauna", "SaunaVapor"])
async def test_sauna_with_evaporator(control_type):
    control = make_control(control_type, UUID, STATES, details={"hasVaporizer": True, "hasDoorSensor": True})
    sensors = build(Platform.SENSOR, control).by_key()
    binary = build(Platform.BINARY_SENSOR, control).by_key()
    switches = build(Platform.SWITCH, control)
    selects = build(Platform.SELECT, control)
    numbers = build(Platform.NUMBER, control)
    await push([*sensors.values(), *binary.values(), *switches, *selects], active=1, power=1, tempActual=78,
               doorClosed=1, mode=4, humidityActual=48, saunaError=1)
    assert sensors[""].native_value == 78
    assert sensors["humidity"].native_value == 48
    assert sensors["sauna-error"].native_value == "too_hot"
    assert binary["door"].is_on is False  # closed
    assert binary["heating"].is_on is True
    assert switches.by_key()[""].is_on is True
    assert selects[0].current_option == "Herbal automatic"
    await switches.by_key()["fan"].async_turn_off()
    await selects[0].async_select_option("Finnish manual")
    n = numbers.by_key()
    await n["temp-target"].async_set_native_value(85)
    await n["humidity-target"].async_set_native_value(50)
    assert switches.sent == ["fanoff"]
    assert selects.sent == ["mode/1"]
    assert numbers.sent == ["temp/85", "humidity/50"]


def test_sauna_without_evaporator_or_door():
    control = make_control("Sauna", UUID, STATES, details={"hasVaporizer": False, "hasDoorSensor": False})
    assert build(Platform.SELECT, control) == []
    assert "humidity" not in build(Platform.SENSOR, control).by_key()
    assert "door" not in build(Platform.BINARY_SENSOR, control).by_key()
    assert list(build(Platform.NUMBER, control).by_key()) == ["temp-target"]


async def test_buttons():
    buttons = build(Platform.BUTTON, make_control("Sauna", UUID, STATES))
    await push(buttons, tempTarget=80)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["pulse", "starttimer", "ontemp/80"]
