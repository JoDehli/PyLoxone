"""Climate controllers (ClimateController, ClimateControllerUS), structure file 17.3.

The main sensor is ``LoxoneClimateController`` in ``sensor.py``: the demand
of the room controllers (state ``controls``), which it also hands to them.
This module adds the other states and the commands of the spec. The
temperatures have no format: they use the Miniserver's unit.

ClimateController (Miniserver 10.0): sensors ``currentMode``,
``currentAutomatic``, ``temperatureBoundaryInfo``, ``actualOutdoorTemp`` and
``averageOutdoorTemp`` (-1000 = none), ``overwriteReason``, ``infoText``,
``nextMaintenance``, ``standbyReason``; binary sensors excess heat / cool
(``excessEnergy`` bits 0 / 1); select ``autoMode`` (``autoMode/{mode}``) and
numbers ``heatingTempBoundary`` / ``coolingTempBoundary``
(``setHeatingBoundary/{t}``, ``setCoolingBoundary/{t}``), each a sensor
instead when the logic sets it (``connectedParameters`` bits 0, 13, 14);
select ``serviceMode`` (``setServiceMode/{n}``); switch ``ventilation``
(``ventilation/{1|0}``); button ``resetMaintenance``.

ClimateControllerUS (Miniserver 12.1; the spec counts bits from 1): select
``mode`` (``setMode/{mode}``, a sensor when the logic sets it:
``connectedInputs`` bit 1); sensors ``currentStatus`` (the active bits),
``humidity``, ``actualOutdoorTemp``, ``threshold``, ``demandHeat``,
``demandCool``, ``thresholdH`` / ``thresholdC`` (17.1, separate thresholds),
``stage`` (off, first, second), ``outdoorTempInfo`` (not enough data, ok, no
data) and ``outdoorTempMode`` (not used, 48 h average, expected 48 h,
current), ``fanTimerUntil``, ``modeTimerUntil``, ``emergencyTimerUntil``;
select ``serviceMode`` (``setServiceMode/{n}``, 15.1); numbers ``minimumTempCooling`` /
``maximumTempHeating`` (``setMinimumTempCooling/{t}``,
``setMaximumTempHeating/{t}``; sensors when ``connectedParameters`` bits 6 /
7 are set); switches ``fan`` (``ventilation/{1|0}``) and
``emergencyOverride`` (``useEmergency/{1|0}``), sensors when the logic sets
them (``connectedInputs``); binary sensors excess heat / cool
(``ExcessEnergy`` bits 1 / 2).

The US timers are date and time pickers (``datetime``), with a stop
button each: "Fan timer" (``startVentilationTimer/{until}``), "Emergency
heat timer" (``startEmergencyTimer/{until}``, not when the logic sets the
emergency input) and "Mode timer"
(``startmodetimer/{mode}/{until}/{modeend}``, not when the logic sets the
mode): it keeps the current mode until the picked time and then switches
to the mode of the select "Mode after timer" (kept in Home Assistant only).
``until`` is in seconds since 2009 (UTC); stop = 0. A timer without an end
(-1) shows no time and the attribute ``endless``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform

import datetime as dt

from homeassistant.components.button import ButtonEntity
from homeassistant.components.datetime import DateTimeEntity
from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.restore_state import RestoreEntity

from ..const import DOMAIN
from ..helpers import LOXONE_EPOCH
from .base import ControlEntity, SetupContext
from .spec import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    SpecNumber,
    SpecSensor,
    SwitchSpec,
    build_spec_entities,
    integer,
    loxone_time,
    mapped,
    number,
    spec_controls,
    temperature_unit,
    text,
    unix_time,
)

# --- ClimateController -------------------------------------------------------------
CURRENT_MODES = {0: "no_requirement", 1: "heating", 2: "cooling", 3: "heating_boost", 4: "cooling_boost",
                 5: "service_mode", 6: "external_heater"}
AUTO_MODES = {-1: "Off", 0: "Heating and cooling", 1: "Heating", 2: "Cooling"}
CURRENT_AUTOMATIC = {0: "conditions", 1: "average_temperature"}
BOUNDARY_INFO = {0: "not_enough_data", 1: "ok", 2: "no_data"}
OVERWRITE_REASONS = {0: "automatic", 1: "boost", 2: "external_heater", 3: "stop", 4: "custom_info"}
SERVICE_MODES = {0: "Off", 1: "Standby", 2: "Heating on", 3: "Cooling on", 4: "Fan on"}
STANDBY_REASONS = {0: "not_in_standby", 1: "no_request", 2: "demand_below_threshold", 3: "outdoor_temperature"}

# connectedParameters (bit index): set by logic, the command is refused.
PARAM_MODE, PARAM_HEATING_BOUNDARY, PARAM_COOLING_BOUNDARY = 0, 13, 14

# --- ClimateControllerUS (bits counted from 1) ------------------------------------
US_MODES = {0: "Off", 1: "Heating and cooling", 2: "Heating", 3: "Cooling"}
US_STATUS = {1: "Heating first stage", 2: "Heating second stage", 3: "Heating emergency",
             4: "Cooling first stage", 5: "Cooling second stage", 6: "Switching to cool",
             7: "Switching to heat", 8: "Delayed by reversing valve", 9: "Delayed by fan overrun time",
             10: "Delayed by minimum off time", 11: "Heat needed but too hot outside",
             12: "Cool needed but too cold outside", 13: "Cooling demand too low", 14: "Heating demand too low"}
US_INPUT_MODE, US_INPUT_EMERGENCY = 1, 5
US_STAGES = {0: "off", 1: "first_stage", 2: "second_stage"}
OUTDOOR_TEMP_INFO = {0: "not_enough_data", 1: "ok", 2: "no_data"}
OUTDOOR_TEMP_MODES = {0: "not_used", 1: "average_48h", 2: "expected_48h", 3: "current"}
US_PARAM_MIN_COOLING, US_PARAM_MAX_HEATING = 6, 7
NO_TEMPERATURE = -1000


def _bit(mask_key: str, bit: int):
    """``when``: bit ``bit`` (index) of ``details[mask_key]`` is set."""
    return lambda control: bool((integer((control.get("details") or {}).get(mask_key)) or 0) & (1 << bit))


def _not(condition):
    return lambda control: not condition(control)


def _temperature(value: Any) -> float | None:
    result = number(value)
    return None if result is None or result <= NO_TEMPERATURE else result


def _flag_bit(bit: int):
    def is_on(value: Any) -> bool | None:
        mask = integer(value)
        return None if mask is None else bool(mask & (1 << bit))

    return is_on


def _bit_names(names: Mapping[int, str], first: int = 0):
    """The names of the set bits (``first`` = the number of the lowest bit)."""

    def value(raw: Any) -> str | None:
        mask = integer(raw)
        if mask is None:
            return None
        active = [name for bit, name in names.items() if mask & (1 << (bit - first))]
        return ", ".join(active) if active else "none"

    return value


def _timer(value: Any):
    """Seconds since 2009 until a timer ends; 0 = no timer, -1 = no end (None)."""
    return loxone_time(value)


def _timer_attributes(raw: Any, control: dict) -> dict:
    return {"endless": integer(raw) == -1}


def _temperature_entities(control: dict, ctx: SetupContext, platform: Platform) -> list:
    """The temperatures in the Miniserver's unit: sensors, and numbers for the setpoints."""
    unit = temperature_unit(ctx.loxconfig)
    temp = {"device_class": SensorDeviceClass.TEMPERATURE, "unit": unit, "state_class": SensorStateClass.MEASUREMENT,
            "value": _temperature}
    us = control.get("type") == "ClimateControllerUS"

    def setpoint(key, state, name, command, by_logic):
        return (
            NumberSpec(key=key, state=state, name=name, command=command, min=-40, max=60, step=0.5, unit=unit,
                       device_class=NumberDeviceClass.TEMPERATURE, mode=NumberMode.BOX,
                       when=_not(by_logic), category=EntityCategory.CONFIG),
            SensorSpec(key=key, state=state, name=name, when=by_logic, **temp),
        )

    if us:
        setpoints = (
            setpoint("min-temp-cooling", "minimumTempCooling", "Minimum temperature for cooling",
                     "setMinimumTempCooling/{value}", _bit("connectedParameters", US_PARAM_MIN_COOLING - 1)),
            setpoint("max-temp-heating", "maximumTempHeating", "Maximum temperature for heating",
                     "setMaximumTempHeating/{value}", _bit("connectedParameters", US_PARAM_MAX_HEATING - 1)),
        )
        sensors = [SensorSpec(key="outdoor-temp", state="actualOutdoorTemp", name="Outdoor temperature", **temp),
                   SensorSpec(key="protection-temp", state="protectionTemp", name="Protection temperature",
                              category=EntityCategory.DIAGNOSTIC, **temp)]
    else:
        setpoints = (
            setpoint("heating-boundary", "heatingTempBoundary", "Heating boundary", "setHeatingBoundary/{value}",
                     _bit("connectedParameters", PARAM_HEATING_BOUNDARY)),
            setpoint("cooling-boundary", "coolingTempBoundary", "Cooling boundary", "setCoolingBoundary/{value}",
                     _bit("connectedParameters", PARAM_COOLING_BOUNDARY)),
        )
        sensors = [SensorSpec(key="outdoor-temp", state="actualOutdoorTemp", name="Outdoor temperature", **temp),
                   SensorSpec(key="average-outdoor-temp", state="averageOutdoorTemp",
                              name="Average outdoor temperature", **temp)]
    if platform is Platform.NUMBER:
        return build_spec_entities(control, [number_spec for number_spec, _ in setpoints], SpecNumber)
    return build_spec_entities(control, [*sensors, *(sensor for _, sensor in setpoints)], SpecSensor)


def _climate_controller_sensor(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneClimateController

    return [LoxoneClimateController(**{**control, "type": "climate_controller", "hass": ctx.hass}),
            *_temperature_entities(control, ctx, Platform.SENSOR)]


def _numbers(control: dict, ctx: SetupContext) -> list:
    return _temperature_entities(control, ctx, Platform.NUMBER)


_EXTRA = {Platform.SENSOR: _climate_controller_sensor, Platform.NUMBER: _numbers}

# --- ClimateControllerUS timers --------------------------------------------------
TIMER_ENDLESS = -1
MODE_AFTER_TIMER_KEY = "mode-after-timer"


def _loxone_seconds(value: dt.datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.UTC)
    return int((value - LOXONE_EPOCH).total_seconds())


class ClimateTimer(ControlEntity, DateTimeEntity):
    """When a timer of the controller ends; picking a time starts it."""

    def __init__(self, control: dict, *, key: str, state: str, name: str, command: str, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        states = control.get("states") or {}
        self._uuid = states.get(state)
        self._mode_uuid = states.get("mode")
        self._command = command
        self._raw: Any = None
        self._mode: int | None = None
        self._attr_native_value = None

    async def event_handler(self, e) -> None:
        changed = False
        if self._uuid in e.data:
            self._raw = e.data[self._uuid]
            self._attr_native_value = loxone_time(self._raw)
            changed = True
        if self._mode_uuid and self._mode_uuid in e.data:
            self._mode = integer(e.data[self._mode_uuid])
            changed = True
        if changed:
            self.async_write_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        return {"endless": integer(self._raw) == TIMER_ENDLESS}

    def command(self, until: int) -> str:
        return self._command.format(until=until)

    async def async_set_value(self, value: dt.datetime) -> None:
        until = _loxone_seconds(value)
        if until <= _loxone_seconds(dt.datetime.now(dt.UTC)):
            raise ServiceValidationError("The timer must end in the future")
        self.send(self.command(until))


class _ModeTimerCommand:
    """``startmodetimer/{mode}/{until}/{modeend}``: the current mode, then
    the mode of the select "Mode after timer" (``until`` 0 stops the timer
    and switches to that mode too)."""

    control: dict
    _mode: int | None

    def _mode_after(self) -> int:
        name = None
        hass = getattr(self, "hass", None)
        if hass is not None:
            entity_id = er.async_get(hass).async_get_entity_id(
                "select", DOMAIN, f"{self.control['uuidAction']}-{MODE_AFTER_TIMER_KEY}")
            state = hass.states.get(entity_id) if entity_id else None
            name = state.state if state else None
        for mode, option in US_MODES.items():
            if option == name:
                return mode
        return 1 if self._mode is None else self._mode  # Heating and cooling

    def _mode_timer_command(self, until: int) -> str:
        if self._mode is None:
            raise ServiceValidationError("The current mode of the controller is not known yet")
        return f"startmodetimer/{self._mode}/{until}/{self._mode_after()}"


class ModeTimer(_ModeTimerCommand, ClimateTimer):
    """The current mode until the picked time, then "Mode after timer"."""

    def command(self, until: int) -> str:
        return self._mode_timer_command(until)


class ModeTimerStop(_ModeTimerCommand, ControlEntity, ButtonEntity):
    """Ends the mode timer now; the controller switches to "Mode after timer"."""

    _attr_icon = "mdi:timer-off-outline"

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="mode-timer-stop", suffix="Stop mode timer")
        self._mode_uuid = (control.get("states") or {}).get("mode")
        self._mode = None

    async def event_handler(self, e) -> None:
        if self._mode_uuid in e.data:
            self._mode = integer(e.data[self._mode_uuid])

    async def async_press(self) -> None:
        self.send(self._mode_timer_command(0))


class ModeAfterTimerSelect(ControlEntity, SelectEntity, RestoreEntity):
    """The mode after the mode timer; only kept in Home Assistant."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:timer-cog-outline"
    _attr_options = list(US_MODES.values())

    def __init__(self, control: dict) -> None:
        super().__init__(control, key=MODE_AFTER_TIMER_KEY, suffix="Mode after timer")
        self._attr_current_option = US_MODES[1]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in self._attr_options:
            self._attr_current_option = last.state

    async def event_handler(self, e) -> None:
        """Nothing from the Miniserver."""

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            raise ServiceValidationError(f"Unknown mode {option!r}")
        self._attr_current_option = option
        self.async_write_ha_state()


def _mode_by_logic(control: dict) -> bool:
    return _bit("connectedInputs", US_INPUT_MODE - 1)(control)


def _emergency_by_logic(control: dict) -> bool:
    return _bit("connectedInputs", US_INPUT_EMERGENCY - 1)(control)


def _timers(control: dict, ctx: SetupContext) -> list:
    states = control.get("states") or {}
    timers = []
    if states.get("fanTimerUntil"):
        timers.append(ClimateTimer(control, key="fan-timer", state="fanTimerUntil", name="Fan timer",
                                   command="startVentilationTimer/{until}", icon="mdi:fan-clock"))
    if states.get("emergencyTimerUntil") and not _emergency_by_logic(control):
        timers.append(ClimateTimer(control, key="emergency-timer", state="emergencyTimerUntil",
                                   name="Emergency heat timer", command="startEmergencyTimer/{until}",
                                   icon="mdi:fire-alert"))
    if _has_mode_timer(control):
        timers.append(ModeTimer(control, key="mode-timer", state="modeTimerUntil", name="Mode timer",
                                command="", icon="mdi:timer-outline"))
    return timers


def _has_mode_timer(control: dict) -> bool:
    states = control.get("states") or {}
    return bool(states.get("modeTimerUntil") and states.get("mode")) and not _mode_by_logic(control)


def _mode_after_timer(control: dict, ctx: SetupContext) -> list:
    return [ModeAfterTimerSelect(control)] if _has_mode_timer(control) else []


def _mode_timer_stop(control: dict, ctx: SetupContext) -> list:
    return [ModeTimerStop(control)] if _has_mode_timer(control) else []


_US_EXTRA = {**_EXTRA, Platform.DATETIME: _timers, Platform.SELECT: _mode_after_timer,
             Platform.BUTTON: _mode_timer_stop}
_DIAG = {"category": EntityCategory.DIAGNOSTIC}


def _enum(key: str, state: str, name: str, options: Mapping[int, str], **kwargs) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.ENUM,
                      options=tuple(options.values()), value=mapped(options), **kwargs)


CONTROLS = spec_controls(
    ("ClimateController",),
    extra=_EXTRA,
    sensors=(
        _enum("current-mode", "currentMode", "Current mode", CURRENT_MODES, icon="mdi:thermostat"),
        _enum("current-automatic", "currentAutomatic", "Automatic by", CURRENT_AUTOMATIC, **_DIAG),
        _enum("boundary-info", "temperatureBoundaryInfo", "Temperature boundary data", BOUNDARY_INFO, **_DIAG),
        _enum("overwrite-reason", "overwriteReason", "Overwrite reason", OVERWRITE_REASONS),
        SensorSpec(key="info-text", state="infoText", name="Info", value=text, icon="mdi:information-outline"),
        _enum("standby-reason", "standbyReason", "Standby reason", STANDBY_REASONS),
        SensorSpec(key="next-maintenance", state="nextMaintenance", name="Next maintenance",
                   device_class=SensorDeviceClass.TIMESTAMP, value=unix_time, **_DIAG),
        # The automatic mode when the logic sets it.
        _enum("auto-mode", "autoMode", "Automatic mode", AUTO_MODES, when=_bit("connectedParameters", PARAM_MODE)),
    ),
    selects=(
        SelectSpec(key="auto-mode", state="autoMode", name="Automatic mode", command="autoMode/{value}",
                   options=AUTO_MODES, when=_not(_bit("connectedParameters", PARAM_MODE)), icon="mdi:thermostat-auto"),
        SelectSpec(key="service-mode", state="serviceMode", name="Service mode", command="setServiceMode/{value}",
                   options=SERVICE_MODES, category=EntityCategory.CONFIG, icon="mdi:wrench"),
    ),
    binary_sensors=(
        BinarySpec(key="excess-heat", state="excessEnergy", name="Excess heat", is_on=_flag_bit(0),
                   icon="mdi:fire"),
        BinarySpec(key="excess-cool", state="excessEnergy", name="Excess cool", is_on=_flag_bit(1),
                   icon="mdi:snowflake"),
    ),
    switches=(
        SwitchSpec(key="ventilation", state="ventilation", name="Ventilation", on="ventilation/1",
                   off="ventilation/0", icon="mdi:fan"),
    ),
    buttons=(
        ButtonSpec(key="reset-maintenance", command="resetMaintenance", name="Reset maintenance",
                   state="nextMaintenance", category=EntityCategory.CONFIG, icon="mdi:wrench-clock"),
    ),
) + spec_controls(
    ("ClimateControllerUS",),
    extra=_US_EXTRA,
    sensors=(
        _enum("mode", "mode", "Mode", US_MODES, when=_bit("connectedInputs", US_INPUT_MODE - 1)),
        SensorSpec(key="current-status", state="currentStatus", name="Current status",
                   value=_bit_names(US_STATUS, first=1), icon="mdi:thermostat"),
        SensorSpec(key="humidity", state="humidity", name="Humidity", device_class=SensorDeviceClass.HUMIDITY,
                   unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="threshold", state="threshold", name="Threshold", unit=PERCENTAGE, **_DIAG),
        SensorSpec(key="demand-heat", state="demandHeat", name="Heating demand", unit=PERCENTAGE,
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:fire"),
        SensorSpec(key="demand-cool", state="demandCool", name="Cooling demand", unit=PERCENTAGE,
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:snowflake"),
        SensorSpec(key="threshold-heat", state="thresholdH", name="Heating threshold", unit=PERCENTAGE, **_DIAG),
        SensorSpec(key="threshold-cool", state="thresholdC", name="Cooling threshold", unit=PERCENTAGE, **_DIAG),
        SensorSpec(key="stage", state="stage", name="Stage", device_class=SensorDeviceClass.ENUM,
                   options=tuple(US_STAGES.values()), value=mapped(US_STAGES), icon="mdi:stairs"),
        SensorSpec(key="outdoor-temp-info", state="outdoorTempInfo", name="Outdoor temperature data",
                   device_class=SensorDeviceClass.ENUM, options=tuple(OUTDOOR_TEMP_INFO.values()),
                   value=mapped(OUTDOOR_TEMP_INFO), **_DIAG),
        SensorSpec(key="outdoor-temp-mode", state="outdoorTempMode", name="Outdoor temperature used",
                   device_class=SensorDeviceClass.ENUM, options=tuple(OUTDOOR_TEMP_MODES.values()),
                   value=mapped(OUTDOOR_TEMP_MODES), **_DIAG),
        SensorSpec(key="fan-timer", state="fanTimerUntil", name="Fan timer until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_timer, attributes=_timer_attributes),
        SensorSpec(key="mode-timer", state="modeTimerUntil", name="Mode timer until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_timer, attributes=_timer_attributes),
        SensorSpec(key="emergency-timer", state="emergencyTimerUntil", name="Emergency heat until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=_timer, attributes=_timer_attributes),
    ),
    selects=(
        SelectSpec(key="mode", state="mode", name="Mode", command="setMode/{value}", options=US_MODES,
                   when=_not(_bit("connectedInputs", US_INPUT_MODE - 1)), icon="mdi:thermostat-auto"),
        SelectSpec(key="service-mode", state="serviceMode", name="Service mode", command="setServiceMode/{value}",
                   options=SERVICE_MODES, category=EntityCategory.CONFIG, icon="mdi:wrench"),
    ),
    binary_sensors=(
        BinarySpec(key="excess-heat", state="ExcessEnergy", name="Excess heat", is_on=_flag_bit(0), icon="mdi:fire"),
        BinarySpec(key="excess-cool", state="ExcessEnergy", name="Excess cool", is_on=_flag_bit(1),
                   icon="mdi:snowflake"),
        BinarySpec(key="emergency", state="emergencyOverride", name="Emergency heat",
                   when=_bit("connectedInputs", US_INPUT_EMERGENCY - 1), device_class=BinarySensorDeviceClass.HEAT),
    ),
    buttons=(
        ButtonSpec(key="fan-timer-stop", command="startVentilationTimer/0", name="Stop fan timer",
                   state="fanTimerUntil", icon="mdi:timer-off-outline"),
        ButtonSpec(key="emergency-timer-stop", command="startEmergencyTimer/0", name="Stop emergency heat timer",
                   state="emergencyTimerUntil", when=_not(_bit("connectedInputs", US_INPUT_EMERGENCY - 1)),
                   icon="mdi:timer-off-outline"),
    ),
    switches=(
        SwitchSpec(key="fan", state="fan", name="Fan", on="ventilation/1", off="ventilation/0", icon="mdi:fan"),
        SwitchSpec(key="emergency", state="emergencyOverride", name="Emergency heat", on="useEmergency/1",
                   off="useEmergency/0", when=_not(_bit("connectedInputs", US_INPUT_EMERGENCY - 1)),
                   icon="mdi:fire-alert"),
    ),
)
