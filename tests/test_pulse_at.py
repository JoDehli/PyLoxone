"""PulseAt against the structure file 17.3."""

from homeassistant.const import Platform

from custom_components.loxone.controls.pulse_at import clock_time
from tests.spec_helpers import build, make_control, push

UUID = "pa000000-0000-0000-ffff000000000001"
STATES = ["isActive", "startTime", "oneTimePulseDate", "pulseDuration", "type"]


def test_clock_time():
    assert clock_time(23400) == "06:30"
    assert clock_time(23405) == "06:30:05"
    assert clock_time(-1) is None and clock_time(None) is None


async def test_states_and_commands():
    control = make_control("PulseAt", UUID, STATES, name="Feed fish")
    binary = build(Platform.BINARY_SENSOR, control)
    sensors = build(Platform.SENSOR, control).by_key()
    numbers = build(Platform.NUMBER, control)
    duration = numbers.by_key()["pulse-duration"]
    await push([*binary, *sensors.values(), *numbers], isActive=1, startTime=28800, oneTimePulseDate=0,
               pulseDuration=5)
    assert binary[0].is_on is True
    assert sensors["start-time"].native_value == "08:00"
    assert sensors["one-time-pulse"].native_value is None
    assert "pulse-duration" not in sensors
    assert duration.native_value == 5
    await duration.async_set_native_value(10)
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert numbers.sent == ["setPulseDuration/10"]
    assert buttons.sent == ["pulse", "setOneTimePulse/0"]


def test_locked_duration_is_a_sensor():
    control = make_control("PulseAt", UUID, STATES, details={"pulseDurationLocked": True})
    assert list(build(Platform.NUMBER, control).by_key()) == ["type"]
    assert "pulse-duration" in build(Platform.SENSOR, control).by_key()
