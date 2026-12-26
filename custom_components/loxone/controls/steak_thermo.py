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
``setDisplayBrightness/{0-100}``.

The sensors' targets and names (``sensorInfo``, JSON ``[{name, connected,
target}]``, left to right) are the numbers "Yellow target" / "Green target"
and the texts "Yellow name" / "Green name"; both send
``setSensor/{index}/{target}/{name}`` with the other value as it is. The
binary sensors "Yellow connected" / "Green connected" come from
``sensorInfo`` too. The select "Active control" lists ``availableControls``
(JSON ``[{name, uuid}]``) and shows ``activeControl`` (index);
``setActive/{index}``. ``currentTemperatures`` (JSON list) is the
diagnostic sensor "Temperatures" (disabled by default: the two temperature
sensors show the same values).

The alarm events are diagnostic sensors: "Sensor alarms" (``sensorAlarms``,
JSON ``[{text, time, ringing}]``) shows how many ring, with the list as the
attribute ``alarms``; "Timer alarm at" (``timerAlarm``, JSON ``{text, time,
ringing}``) shows when the timer alarm went off, with ``text`` and
``ringing``. ``time`` is seconds since 2009.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.components.text import TextEntity
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfTime
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .base import MultiStateEntity, SetupContext
from .spec import (
    BinarySpec,
    online,
    ButtonSpec,
    NumberSpec,
    SensorSpec,
    SpecSensor,
    SwitchSpec,
    build_spec_entities,
    integer,
    json_value,
    loxone_time,
    mapped,
    number,
    spec_controls,
    temperature_unit,
    text,
)

DEVICE_STATE = {0: "running", 1: "offline", 2: "off", 3: "error", 4: "asleep"}
# Index in sensorInfo / setSensor -> (key prefix, name prefix, target state).
SENSORS = ((0, "yellow", "Yellow", "targetYellow"), (1, "green", "Green", "targetGreen"))
POWER_MODE = {1: "dc", 2: "battery"}


def _alarm(entry: Any) -> dict | None:
    """One alarm event {text, time, ringing}; time as a local ISO string."""
    if not isinstance(entry, dict):
        return None
    at = loxone_time(entry.get("time"))
    return {"text": text(entry.get("text")) or None, "time": dt_util.as_local(at).isoformat() if at else None,
            "ringing": bool(entry.get("ringing"))}


def _sensor_alarms(value: Any) -> int | None:
    alarms = json_value(value)
    return sum(1 for a in alarms if isinstance(a, dict) and a.get("ringing")) if isinstance(alarms, list) else None


def _sensor_alarm_attributes(value: Any, control: dict) -> dict:
    alarms = json_value(value)
    return {"alarms": [a for a in map(_alarm, alarms) if a]} if isinstance(alarms, list) else {}


def _timer_alarm_at(value: Any):
    alarm = json_value(value)
    return loxone_time(alarm.get("time")) if isinstance(alarm, dict) else None


def _timer_alarm_attributes(value: Any, control: dict) -> dict:
    alarm = _alarm(json_value(value))
    return {"text": alarm["text"], "ringing": alarm["ringing"]} if alarm else {}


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


class _SteakEntity(MultiStateEntity):
    """Reads several states of the control (``_uses``)."""

    def _sensor_info(self, index: int) -> dict:
        info = json_value(self._values.get("sensorInfo"))
        if isinstance(info, list) and index < len(info) and isinstance(info[index], dict):
            return info[index]
        return {}


class _SensorSetting(_SteakEntity):
    _uses = ("sensorInfo",)

    def __init__(self, control: dict, index: int, target_state: str, *, key: str, name: str, icon: str) -> None:
        super().__init__(control, key=key, name=name, icon=icon, uses=("sensorInfo", target_state))
        self._index = index
        self._target_state = target_state
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def _target(self) -> float | None:
        target = number(self._values.get(self._target_state))
        return target if target is not None else number(self._sensor_info(self._index).get("target"))

    @property
    def _sensor_name(self) -> str:
        return str(self._sensor_info(self._index).get("name") or "")

    def _set_sensor(self, target: float | None, name: str) -> None:
        if target is None:
            raise ServiceValidationError("The target temperature of the sensor is not known yet")
        if "/" in name:
            raise ServiceValidationError("The name must not contain '/'")
        self.send(f"setSensor/{self._index}/{target:g}/{name}")


class SteakTargetNumber(_SensorSetting, NumberEntity):
    """The target temperature of a sensor (``setSensor``, keeps its name)."""

    def __init__(self, control: dict, index: int, key: str, name: str, target_state: str, unit: str) -> None:
        super().__init__(control, index, target_state, key=f"{key}-target-set", name=f"{name} target",
                         icon="mdi:thermometer-check")
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = 0
        self._attr_native_max_value = 300 if unit != "°F" else 572
        self._attr_native_step = 1
        self._attr_mode = NumberMode.BOX
        self._attr_entity_category = None

    @property
    def native_value(self) -> float | None:
        return self._target

    async def async_set_native_value(self, value: float) -> None:
        self._set_sensor(value, self._sensor_name)


class SteakNameText(_SensorSetting, TextEntity):
    """The name of a sensor (``setSensor``, keeps its target)."""

    _attr_native_max = 64

    def __init__(self, control: dict, index: int, key: str, name: str, target_state: str) -> None:
        super().__init__(control, index, target_state, key=f"{key}-name", name=f"{name} name", icon="mdi:rename")

    @property
    def native_value(self) -> str | None:
        return self._sensor_name if "sensorInfo" in self._values else None

    async def async_set_value(self, value: str) -> None:
        self._set_sensor(self._target, value)


class SteakConnectedSensor(_SteakEntity, BinarySensorEntity):
    """``sensorInfo[i].connected``."""

    _uses = ("sensorInfo",)

    def __init__(self, control: dict, index: int, key: str, name: str) -> None:
        super().__init__(control, key=f"{key}-connected", name=f"{name} connected", icon="mdi:thermometer-probe")
        self._index = index
        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        connected = self._sensor_info(self._index).get("connected")
        return None if connected is None else bool(connected)


class SteakActiveControlSelect(_SteakEntity, SelectEntity):
    """The control the device shows: ``availableControls`` by name, ``setActive/{index}``."""

    _uses = ("availableControls", "activeControl")

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="active-control", name="Active control", icon="mdi:remote")
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def _controls(self) -> list[str]:
        controls = json_value(self._values.get("availableControls"))
        if not isinstance(controls, list):
            return []
        return [str(c.get("name") or c.get("uuid") or i) if isinstance(c, dict) else str(c)
                for i, c in enumerate(controls)]

    @property
    def available(self) -> bool:
        # No options before the Miniserver sends availableControls.
        return bool(self._controls) and super().available

    @property
    def options(self) -> list[str]:
        return list(dict.fromkeys(self._controls))

    @property
    def current_option(self) -> str | None:
        index = integer(self._values.get("activeControl"))
        controls = self._controls
        return controls[index] if index is not None and 0 <= index < len(controls) else None

    async def async_select_option(self, option: str) -> None:
        if option not in self._controls:
            raise ServiceValidationError(f"Unknown control {option!r}")
        self.send(f"setActive/{self._controls.index(option)}")


class SteakTemperaturesSensor(_SteakEntity, SensorEntity):
    """``currentTemperatures``: the temperatures left to right, as text; the list as attribute."""

    _uses = ("currentTemperatures",)

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="temperatures", name="Temperatures", icon="mdi:thermometer-lines")
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_entity_registry_enabled_default = False

    @property
    def _list(self) -> list[float | None]:
        values = json_value(self._values.get("currentTemperatures"))
        return [number(v) for v in values] if isinstance(values, list) else []

    @property
    def native_value(self) -> str | None:
        values = self._list
        return ", ".join("-" if v is None else f"{v:g}" for v in values) if values else None

    def _extra_attributes(self) -> dict[str, Any]:
        return {"temperatures": self._list}


def _has(control: dict, *states: str) -> bool:
    return all((control.get("states") or {}).get(state) for state in states)


def _sensor_settings(platform):
    def factory(control: dict, ctx: SetupContext) -> list:
        unit = temperature_unit(ctx.loxconfig)
        if platform == Platform.NUMBER:
            return [SteakTargetNumber(control, i, key, name, state, unit)
                    for i, key, name, state in SENSORS if _has(control, "sensorInfo")]
        if platform == Platform.TEXT:
            return [SteakNameText(control, i, key, name, state)
                    for i, key, name, state in SENSORS if _has(control, "sensorInfo")]
        if platform == Platform.BINARY_SENSOR:
            return [SteakConnectedSensor(control, i, key, name)
                    for i, key, name, _ in SENSORS if _has(control, "sensorInfo")]
        if platform == Platform.SELECT:
            return [SteakActiveControlSelect(control)] if _has(control, "availableControls", "activeControl") else []
        return []
    return factory


def _sensors(control: dict, ctx: SetupContext) -> list:
    entities = _temperatures(control, ctx)
    if _has(control, "currentTemperatures"):
        entities.append(SteakTemperaturesSensor(control))
    return entities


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
        SensorSpec(key="sensor-alarms", state="sensorAlarms", name="Sensor alarms", value=_sensor_alarms,
                   attributes=_sensor_alarm_attributes, icon="mdi:bell-alert", category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="timer-alarm-at", state="timerAlarm", name="Timer alarm at",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_timer_alarm_at,
                   attributes=_timer_alarm_attributes, category=EntityCategory.DIAGNOSTIC),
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
    extra={Platform.SENSOR: _sensors,
           **{platform: _sensor_settings(platform)
              for platform in (Platform.NUMBER, Platform.TEXT, Platform.BINARY_SENSOR, Platform.SELECT)}},
)
