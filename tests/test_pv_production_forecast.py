"""PVProductionForecast against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "pv000000-0000-0000-ffff000000000001"
STATES = ["inputperiod", "period", "today", "tomorrow", "after", "ready", "timestamp", "errorInfo"]
CONTROL = make_control("PVProductionForecast", UUID, STATES, details={"maxPower": 9.9}, name="PV forecast")


async def test_forecast():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    await push([*sensors.values(), *binary.values()], today=21.4, tomorrow=30, after=12, period=4.2, ready=1,
               errorInfo=2)
    assert sensors["today"].native_value == 21.4
    assert sensors["today"].extra_state_attributes["max_power_kwp"] == 9.9
    assert sensors["tomorrow"].native_value == 30
    assert binary["ready"].is_on is True
    assert binary["weather-error"].is_on is True
    assert binary["internet-error"].is_on is False
