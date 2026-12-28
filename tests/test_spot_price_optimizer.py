"""SpotPriceOptimizer against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "so000000-0000-0000-ffff000000000001"
STATES = ["active", "current", "demand", "period", "minRuntime", "manualMax", "cycleFrom", "cycleUntil"]


async def test_states():
    control = make_control("SpotPriceOptimizer", UUID, STATES, details={"format": "%.3f€/kWh"}, name="Boiler")
    sensors = build(Platform.SENSOR, control).by_key()
    binary = build(Platform.BINARY_SENSOR, control)
    await push([*sensors.values(), *binary], active=1, current=0.123, cycleFrom=0)
    assert binary[0].is_on is True
    assert sensors["price"].native_value == 0.123
    assert sensors["price"].native_unit_of_measurement == "€/kWh"
    assert sensors["cycle-from"].native_value is None


async def test_start_uses_current_parameters():
    control = make_control("SpotPriceOptimizer", UUID, STATES)
    buttons = build(Platform.BUTTON, control)
    keys = buttons.by_key()
    await push(list(buttons), demand=3, period=12.5)
    await keys["start"].async_press()
    await keys["cancel"].async_press()
    assert buttons.sent == ["start/3/12.5", "cancel"]


async def test_demand_by_logic_sends_zero():
    control = make_control("SpotPriceOptimizer", UUID, STATES, details={"demandByLogic": True})
    buttons = build(Platform.BUTTON, control)
    await push(list(buttons), demand=3, period=24)
    await buttons.by_key()["start"].async_press()
    assert buttons.sent == ["start/0/24"]
