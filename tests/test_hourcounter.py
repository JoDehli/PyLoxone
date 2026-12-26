"""Hourcounter against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "hh000000-0000-0000-ffff000000000002"
STATES = ["total", "remaining", "lastActivation", "overdue", "maintenanceInterval", "stateUnit", "active",
          "overdueSince"]
CONTROL = make_control("Hourcounter", UUID, STATES, name="Pump hours")


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *binary.values()], total=36000, remaining=0, overdue=1, active=0,
               overdueSince=600, lastActivation=0)
    assert sensors[""].native_value == 36000
    assert sensors["remaining"].native_value == 0
    assert sensors["last-activation"].native_value is None
    assert binary["overdue"].is_on is True
    assert binary["active"].is_on is False


async def test_reset_buttons():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["reset", "resetAll"]
