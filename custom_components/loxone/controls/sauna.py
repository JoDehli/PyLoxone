"""Sauna controller, structure file 17.3 "Sauna".

Covers the sauna controller and the sauna controller with evaporator. The
section names the type Sauna; the evaporator variant may use ``SaunaVapor``
in the JSON (not confirmed here), so both names are registered.

Details: ``hasVaporizer``, ``hasDoorSensor``. States: ``active``, ``power``
(heating), ``tempActual``, ``tempBench``, ``tempTarget``, ``fan``,
``drying``, ``doorClosed``, ``presence``, ``error``, ``saunaError``
(0 none, 1 too hot), ``timer``, ``timerTotal`` (s); with evaporator:
``lessWater``, ``humidityActual``, ``humidityTarget``, ``mode``.

Commands: ``on``, ``off`` (switch), ``fanon``, ``fanoff`` (switch),
``temp/{t}`` and ``humidity/{h}`` (numbers), ``mode/{n}`` (select),
``pulse`` (next phase: off, on, drying, airing) and ``starttimer``
(buttons). ``ontemp/{t}`` (on with a target temperature): the button "On at
target temperature" sends it with the current ``tempTarget``.
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import ServiceValidationError
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, Platform, UnitOfTime

from .base import MultiStateEntity, SetupContext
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
    flag,
    mapped,
    number,
    spec_controls,
    temperature_unit,
)

TYPES = ("Sauna", "SaunaVapor")
MODES = {0: "Off", 1: "Finnish manual", 2: "Humidity manual", 3: "Finnish automatic",
         4: "Herbal automatic", 5: "Soft steam bath automatic", 6: "Warm air bath automatic"}
ERRORS = {0: "none", 1: "too_hot"}


class OnAtTargetButton(MultiStateEntity, ButtonEntity):
    """``ontemp/{t}``: on, with the current target temperature."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="on-at-target", name="On at target temperature", icon="mdi:hot-tub",
                         uses=("tempTarget",))

    async def async_press(self) -> None:
        target = number(self._values.get("tempTarget"))
        if target is None:
            raise ServiceValidationError("The target temperature is not known yet")
        self.send(f"ontemp/{target:g}")


def _on_at_target(control: dict, ctx: SetupContext) -> list:
    return [OnAtTargetButton(control)] if (control.get("states") or {}).get("tempTarget") else []


def _vaporizer(control: dict) -> bool:
    return bool((control.get("details") or {}).get("hasVaporizer"))


def _door(control: dict) -> bool:
    return bool((control.get("details") or {}).get("hasDoorSensor"))


def _temperatures(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)

    def temp(key, state, name, **kw):
        return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                          state_class=SensorStateClass.MEASUREMENT, **kw)

    return build_spec_entities(control, (
        temp("", "tempActual", "", icon="mdi:thermometer"),
        temp("temp-bench", "tempBench", "Bench temperature"),
        temp("temp-target", "tempTarget", "Target temperature"),
    ), SpecSensor)


def _target(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)
    return build_spec_entities(control, (
        NumberSpec(key="temp-target", state="tempTarget", name="Target temperature", command="temp/{value}",
                   min=30, max=110, step=1, unit=unit, device_class=NumberDeviceClass.TEMPERATURE,
                   mode=NumberMode.BOX),
        NumberSpec(key="humidity-target", state="humidityTarget", name="Target humidity", command="humidity/{value}",
                   min=0, max=100, step=1, unit=PERCENTAGE, device_class=NumberDeviceClass.HUMIDITY,
                   mode=NumberMode.BOX, when=_vaporizer),
    ), SpecNumber)


CONTROLS = spec_controls(
    TYPES,
    sensors=(
        SensorSpec(key="humidity", state="humidityActual", name="Humidity", device_class=SensorDeviceClass.HUMIDITY,
                   unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT, when=_vaporizer),
        SensorSpec(key="timer", state="timer", name="Timer remaining", device_class=SensorDeviceClass.DURATION,
                   unit=UnitOfTime.SECONDS),
        SensorSpec(key="timer-total", state="timerTotal", name="Timer duration",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        SensorSpec(key="sauna-error", state="saunaError", name="Error", device_class=SensorDeviceClass.ENUM,
                   options=tuple(ERRORS.values()), value=mapped(ERRORS)),
    ),
    binary_sensors=(
        BinarySpec(key="heating", state="power", name="Heating", device_class=BinarySensorDeviceClass.HEAT),
        BinarySpec(key="drying", state="drying", name="Drying", icon="mdi:weather-windy"),
        BinarySpec(key="door", state="doorClosed", name="Door", device_class=BinarySensorDeviceClass.DOOR,
                   is_on=lambda v: None if flag(v) is None else not flag(v), when=_door),
        BinarySpec(key="presence", state="presence", name="Presence", device_class=BinarySensorDeviceClass.PRESENCE),
        BinarySpec(key="error", state="error", name="Problem", device_class=BinarySensorDeviceClass.PROBLEM),
        BinarySpec(key="less-water", state="lessWater", name="Water low", device_class=BinarySensorDeviceClass.PROBLEM,
                   when=_vaporizer),
    ),
    switches=(
        SwitchSpec(key="", state="active", name="", on="on", off="off", icon="mdi:hot-tub"),
        SwitchSpec(key="fan", state="fan", name="Fan", on="fanon", off="fanoff", icon="mdi:fan"),
    ),
    selects=(
        SelectSpec(key="mode", state="mode", name="Mode", command="mode/{value}", options=MODES, when=_vaporizer),
    ),
    buttons=(
        ButtonSpec(key="next-phase", command="pulse", name="Next phase", icon="mdi:skip-next"),
        ButtonSpec(key="start-timer", command="starttimer", name="Start timer", icon="mdi:timer-sand"),
    ),
    extra={Platform.SENSOR: _temperatures, Platform.NUMBER: _target, Platform.BUTTON: _on_at_target},
)
