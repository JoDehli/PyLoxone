"""SteakThermo (Touch & Grill) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "st000000-0000-0000-ffff000000000001"
STATES = ["temperatureYellow", "temperatureGreen", "targetYellow", "targetGreen", "yellowAlarmActive",
          "greenAlarmActive", "timerAlarmActive", "activeAlarmText", "timerRemaining", "timerInfo", "deviceState",
          "isActive", "touchProtection", "displayAlwaysOnBat", "displayAlwaysOnDc", "displayBrightness",
          "batteryStateOfCharge", "powerMode"]
CONTROL = make_control("SteakThermo", UUID, STATES, name="Grill")


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    numbers = build(Platform.NUMBER, CONTROL).by_key()
    await push([*sensors.values(), *binary.values(), *numbers.values()], temperatureYellow=54, targetYellow=56,
               yellowAlarmActive=1, activeAlarmText="", deviceState=2, timerInfo='{"active": true, "duration": 300}',
               batteryStateOfCharge=80, powerMode=2)
    assert sensors["yellow"].native_value == 54
    assert sensors["yellow-target"].native_value == 56
    assert sensors["alarm-text"].native_value is None
    assert sensors["device-state"].native_value == "off"
    assert sensors["power-mode"].native_value == "battery"
    assert binary["yellow-alarm"].is_on is True
    assert numbers["timer-duration"].native_value == 300


async def test_commands():
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    switches = build(Platform.SWITCH, CONTROL)
    await switches.by_key()["touch-protection"].async_turn_on()
    numbers = build(Platform.NUMBER, CONTROL)
    await numbers.by_key()["display-brightness"].async_set_native_value(70)
    await numbers.by_key()["timer-duration"].async_set_native_value(600)
    assert buttons.sent == ["quitAlarm", "startTimer", "stopTimer", "setThisActive"]
    assert switches.sent == ["setTouchProtection/1"]
    assert numbers.sent == ["setDisplayBrightness/70", "setTimerDuration/600"]
