"""SmokeAlarm (structure file 17.3): states and commands next to the alarm binary sensor."""

from __future__ import annotations

from homeassistant.const import Platform

from custom_components.loxone.controls.smoke_alarm import alarm_time
from custom_components.loxone.controls.spec import LOXONE_EPOCH
from tests.spec_helpers import build, make_control, push

STATES = ["level", "nextLevel", "nextLevelDelay", "nextLevelDelayTotal", "acousticAlarm", "testAlarm",
          "alarmCause", "startTime", "timeServiceMode", "areAlarmSignalsOff", "sensors"]
CONTROL = make_control("SmokeAlarm", "1d000000-0000-0000-ffff000000000001", STATES,
                       details={"hasAcousticAlarm": True, "availableAlarms": 3})


async def test_sensors():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    assert set(sensors) == {"level", "cause", "next-level", "next-level-delay", "next-level-delay-total",
                            "start-time", "service-mode-remaining"}
    await push(sensors.values(), level=2, alarmCause=3, nextLevel=2, nextLevelDelay=12, nextLevelDelayTotal=60,
               startTime=500_000_000, timeServiceMode=99999)
    assert sensors["level"].native_value == "main_alarm"
    assert sensors["cause"].native_value == "smoke, water"
    assert sensors["next-level"].native_value == "acoustic"
    assert (sensors["next-level-delay"].native_value, sensors["next-level-delay-total"].native_value) == (12, 60)
    assert sensors["start-time"].native_value.timestamp() == LOXONE_EPOCH.timestamp() + 500_000_000
    assert sensors["service-mode-remaining"].native_value is None
    assert sensors["service-mode-remaining"].extra_state_attributes["unlimited"] is True
    await push(sensors.values(), alarmCause=0, timeServiceMode=300, level=0)
    assert sensors["cause"].native_value == "none" and sensors["level"].native_value == "none"
    assert sensors["service-mode-remaining"].native_value == 300


def test_alarm_time_as_text():
    assert alarm_time("2026-12-26 10:15:00").hour == 10
    assert alarm_time(0) is None and alarm_time("") is None


async def test_binary_sensors_switch_and_buttons():
    binaries = build(Platform.BINARY_SENSOR, CONTROL)
    await push(binaries, acousticAlarm=1, testAlarm=0, areAlarmSignalsOff=1)
    states = {e.spec.key: e.is_on for e in binaries if hasattr(e, "spec")}
    assert states == {"acoustic-alarm": True, "test-alarm": False, "signals-off": True}
    assert len(binaries) == 4  # and the alarm itself
    switches = build(Platform.SWITCH, CONTROL)
    (switch,) = switches
    await push([switch], timeServiceMode=99999)
    assert switch.is_on
    await switch.async_turn_off()
    await switch.async_turn_on()
    assert switches.sent == ["servicemode/0", "servicemode/1"]
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["mute", "confirm", "startDrill"]


def test_pv_forecast_as_miniservers_name_it():
    control = make_control("PvProductionForecast", "1d000000-0000-0000-ffff000000000002", ["today", "tomorrow"])
    assert build(Platform.SENSOR, control)
