"""Touch & Grill (SteakThermo), structure file 17.3 "SteakThermo".

Sensors are counted from left (yellow) to right (green). States used:
``temperatureYellow``, ``temperatureGreen``, ``targetYellow``,
``targetGreen``, ``yellowAlarmActive``, ``greenAlarmActive``,
``timerAlarmActive``, ``activeAlarmText``, ``timerRemaining`` (s),
``timerInfo`` (JSON: ``active``, ``duration``), ``deviceState`` (0 running,
1 offline, 2 off, 3 error, 4 asleep), ``isActive``, ``touchProtection``,
``displayAlwaysOnBat``, ``displayAlwaysOnDc``, ``displayBrightness`` (%),
``batteryStateOfCharge`` (%), ``powerMode`` (1 DC, 2 battery).

Commands used: ``quitAlarm``, ``startTimer``, ``stopTimer``,
``setThisActive``, ``setTimerDuration/{s}``, ``setTouchProtection/{0|1}``,
``setDisplayAlwaysOnBat/{0|1}``, ``setDisplayAlwaysOnDc/{0|1}``,
``setDisplayBrightness/{0-100}``. Not exposed: ``setSensor`` (target and
name of a sensor) and ``setActive/{index}``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfTime

from .base import SetupContext
from .spec import (
    BinarySpec,
    online,
    ButtonSpec,
    NumberSpec,
    SensorSpec,
    SpecSensor,
    SwitchSpec,
    build_spec_entities,
    json_value,
    mapped,
    number,
    spec_controls,
    temperature_unit,
    text,
)

DEVICE_STATE = {0: "running", 1: "offline", 2: "off", 3: "error", 4: "asleep"}
POWER_MODE = {1: "dc", 2: "battery"}


def _timer_duration(value: Any) -> float | None:
    decoded = json_value(value)
    return number(decoded.get("duration")) if isinstance(decoded, dict) else None


def _temperatures(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)

    def temp(key, state, name, **kw):
        return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                          **kw)

    return build_spec_entities(control, (
        temp("yellow", "temperatureYellow", "Yellow", state_class=SensorStateClass.MEASUREMENT),
        temp("green", "temperatureGreen", "Green", state_class=SensorStateClass.MEASUREMENT),
        temp("yellow-target", "targetYellow", "Yellow target"),
        temp("green-target", "targetGreen", "Green target"),
    ), SpecSensor)


def _switch(key, state, name, command, icon):
    return SwitchSpec(key=key, state=state, name=name, on=f"{command}/1", off=f"{command}/0", icon=icon,
                      category=EntityCategory.CONFIG)


CONTROLS = spec_controls(
    ("SteakThermo",),
    sensors=(
        SensorSpec(key="alarm-text", state="activeAlarmText", name="Alarm", value=lambda v: text(v) or None,
                   icon="mdi:bell-ring"),
        SensorSpec(key="timer-remaining", state="timerRemaining", name="Timer remaining",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="device-state", state="deviceState", name="Device state", device_class=SensorDeviceClass.ENUM,
                   options=tuple(DEVICE_STATE.values()), value=mapped(DEVICE_STATE),
                   category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="battery", state="batteryStateOfCharge", name="Battery", device_class=SensorDeviceClass.BATTERY,
                   unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="power-mode", state="powerMode", name="Power source", device_class=SensorDeviceClass.ENUM,
                   options=tuple(POWER_MODE.values()), value=mapped(POWER_MODE), category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        # deviceState: 0 running and 3 error (it reports), 1 offline, 2 turned off; 4 asleep is unknown.
        online("deviceState", (0, 3), unknown=(4,)),
        BinarySpec(key="yellow-alarm", state="yellowAlarmActive", name="Yellow alarm",
                   device_class=BinarySensorDeviceClass.SOUND),
        BinarySpec(key="green-alarm", state="greenAlarmActive", name="Green alarm",
                   device_class=BinarySensorDeviceClass.SOUND),
        BinarySpec(key="timer-alarm", state="timerAlarmActive", name="Timer alarm",
                   device_class=BinarySensorDeviceClass.SOUND),
        BinarySpec(key="active", state="isActive", name="Active control", category=EntityCategory.DIAGNOSTIC),
    ),
    switches=(
        _switch("touch-protection", "touchProtection", "Touch protection", "setTouchProtection", "mdi:hand-back-left-off"),
        _switch("display-on-battery", "displayAlwaysOnBat", "Display always on (battery)", "setDisplayAlwaysOnBat",
                "mdi:monitor"),
        _switch("display-on-dc", "displayAlwaysOnDc", "Display always on (power)", "setDisplayAlwaysOnDc",
                "mdi:monitor"),
    ),
    numbers=(
        NumberSpec(key="display-brightness", state="displayBrightness", name="Display brightness",
                   command="setDisplayBrightness/{value}", min=0, max=100, step=1, unit=PERCENTAGE,
                   category=EntityCategory.CONFIG, icon="mdi:brightness-6"),
        NumberSpec(key="timer-duration", state="timerInfo", name="Timer duration", command="setTimerDuration/{value}",
                   min=0, max=86400, step=1, unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION,
                   mode=NumberMode.BOX, value=_timer_duration),
    ),
    buttons=(
        ButtonSpec(key="quit-alarm", command="quitAlarm", name="Quit alarm", icon="mdi:bell-off"),
        ButtonSpec(key="start-timer", command="startTimer", name="Start timer", icon="mdi:timer-play"),
        ButtonSpec(key="stop-timer", command="stopTimer", name="Stop timer", icon="mdi:timer-stop"),
        ButtonSpec(key="set-active", command="setThisActive", name="Make active", icon="mdi:check-circle"),
    ),
    extra={Platform.SENSOR: _temperatures},
)
