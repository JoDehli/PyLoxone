"""AC control (ACControl), structure file 17.3 "ACControl".

The climate entity is ``LoxoneAcControl`` in ``climate.py`` (``hvac.py``):
power, mode, target temperature, fan speed and airflow. Miniservers may
send the type as ``AcControl`` or, as the documentation writes it,
``ACControl``; both are registered.

This module adds, on the same device:

* sensors "Pause until" (``pauseUntil``, unix seconds; -1 = the sleep input
  is on: no time, attribute ``constant``), "Pause reason" (``pauseReason``
  bits: timer, door_window, load_shedding, silent_mode, heating_prohibited,
  cooling_prohibited, climate_controller_mode, room_controller_mode),
  "Pause time" (``pauseTime`` s), "Override until" (``Override`` JSON, its
  ``until``; the other keys as attributes), "Default fan speed"
  (``defaultFan``) and "Silent mode" (``silentMode``);
* buttons "Toggle" (``toggle``), "Cancel pause" (``cancelpause``) and
  "Stop override" (``setoverride/0``);
* from ``settings`` (JSON, 15.2): the selects "Default airflow"
  (``setdefaultairflow/{id}``), "Default fan speed"
  (``setdefaultfanspeed/{id}``) and "Automatic mode fan speed"
  (``SetAutomaticModeFanSpeed/{id}``), with the names of ``airflows`` /
  ``fanspeeds`` and "Retain last value" (0); the numbers "Silent mode
  setting" (``setsilentmode/{id}``, 0 = off, 1 = auto, the higher ids are
  not documented) and "Default target temperature"
  (``setdefaulttargettemp/{t}``, -1 = retain the last value).

The actions ``loxone.ac_start_pause`` (``startpause/{s}``),
``loxone.ac_set_override``
(``setoverride/{s}/{mode}/{fanspeed}/{airflow}/{target}``, 0 keeps a value)
and ``loxone.ac_rename`` (``setmodename``, ``setfanspeedname``,
``setairflowname``) are in ``climate.py``. ``GetSettings`` is a request for
what the state ``settings`` already gives.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, Platform, UnitOfTime
from homeassistant.exceptions import ServiceValidationError

from .base import MultiStateEntity, SetupContext
from .spec import ButtonSpec, SensorSpec, integer, json_value, number, spec_controls, temperature_unit, unix_time

TYPES = ("AcControl", "ACControl")
PAUSE_REASONS = ("timer", "door_window", "load_shedding", "silent_mode", "heating_prohibited",
                 "cooling_prohibited", "climate_controller_mode", "room_controller_mode")
RETAIN = "Retain last value"
PAUSE_CONSTANT = -1


def pause_reasons(value: Any) -> str | None:
    bits = integer(value)
    if bits is None:
        return None
    names = [name for bit, name in enumerate(PAUSE_REASONS) if bits & (1 << bit)]
    return ", ".join(names) if names else "none"


def pause_until(value: Any):
    return None if integer(value) == PAUSE_CONSTANT else unix_time(value)


def _override(value: Any) -> dict:
    decoded = json_value(value)
    return decoded if isinstance(decoded, dict) else {}


def names(value: Any) -> dict[int, str]:
    """``fanspeeds`` / ``airflows`` / ``operatingmodes``: ``[{"id", "name"}]`` as {id: name}."""
    decoded = json_value(value)
    result: dict[int, str] = {}
    if isinstance(decoded, list):
        for position, item in enumerate(decoded, start=1):
            if isinstance(item, dict):
                ident = integer(item.get("id"))
                result[position if ident is None else ident] = str(item.get("name") or ident or position)
            elif isinstance(item, str):
                result[position] = item
    return result


def _has(*states: str):
    return lambda control: all((control.get("states") or {}).get(state) for state in states)


class _AcSetting(MultiStateEntity):
    """A value of the ``settings`` JSON (15.2)."""

    def __init__(self, control: dict, *, key: str, name: str, icon: str, setting: str, command: str,
                 uses: tuple[str, ...] = ("settings",)) -> None:
        super().__init__(control, key=key, name=name, icon=icon, uses=uses)
        self._setting = setting
        self._command = command
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def _raw_setting(self) -> Any:
        settings = json_value(self._values.get("settings"))
        return settings.get(self._setting) if isinstance(settings, dict) else None


class AcSettingSelect(_AcSetting, SelectEntity):
    """A default fan speed or airflow; the names come from ``fanspeeds`` / ``airflows``."""

    def __init__(self, control: dict, *, names_state: str, **kwargs) -> None:
        super().__init__(control, uses=("settings", names_state), **kwargs)
        self._names_state = names_state

    @property
    def _ids(self) -> dict[int, str]:
        return {0: RETAIN, **{i: n for i, n in names(self._values.get(self._names_state)).items() if i != 0}}

    @property
    def available(self) -> bool:
        return len(self._ids) > 1 and super().available

    @property
    def options(self) -> list[str]:
        return list(dict.fromkeys(self._ids.values()))

    @property
    def current_option(self) -> str | None:
        ident = integer(self._raw_setting)
        if ident is not None and ident < 0:
            ident = 0  # -1 also means "retain last value" in GetSettings
        return None if ident is None else self._ids.get(ident)

    async def async_select_option(self, option: str) -> None:
        for ident, name in self._ids.items():
            if name == option:
                self.send(self._command.format(value=ident))
                return
        raise ServiceValidationError(f"Unknown option {option!r}")


class AcSettingNumber(_AcSetting, NumberEntity):
    def __init__(self, control: dict, *, minimum: float, maximum: float, step: float,
                 unit: str | None = None, **kwargs) -> None:
        super().__init__(control, **kwargs)
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        self._attr_mode = NumberMode.BOX

    @property
    def native_value(self) -> float | None:
        return number(self._raw_setting)

    async def async_set_native_value(self, value: float) -> None:
        self.send(self._command.format(value=f"{value:g}"))


class AcOverrideSensor(MultiStateEntity, SensorEntity):
    """``Override``: when the override timer ends; its mode, fan speed, airflow and target as attributes."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="override-until", name="Override until", icon="mdi:timer-outline",
                         uses=("Override",))

    @property
    def native_value(self):
        return unix_time(_override(self._values.get("Override")).get("until"))

    def _extra_attributes(self) -> dict[str, Any]:
        override = _override(self._values.get("Override"))
        return {key: override.get(key) for key in ("mode", "fanspeed", "airflow", "target")}


def _sensors(control: dict, ctx: SetupContext) -> list:
    return [AcOverrideSensor(control)] if _has("Override")(control) else []


def _selects(control: dict, ctx: SetupContext) -> list:
    if not _has("settings")(control):
        return []
    entities = []
    for key, name, setting, command, names_state, icon in (
        ("default-airflow", "Default airflow", "DefaultAirflow", "setdefaultairflow/{value}", "airflows",
         "mdi:arrow-oscillating"),
        ("default-fan-speed", "Default fan speed", "DefaultFanspeed", "setdefaultfanspeed/{value}", "fanspeeds",
         "mdi:fan"),
        ("automatic-fan-speed", "Automatic mode fan speed", "AutomaticModeFanspeed",
         "SetAutomaticModeFanSpeed/{value}", "fanspeeds", "mdi:fan-auto"),
    ):
        if _has(names_state)(control):
            entities.append(AcSettingSelect(control, key=key, name=name, icon=icon, setting=setting,
                                            command=command, names_state=names_state))
    return entities


def _numbers(control: dict, ctx: SetupContext) -> list:
    if not _has("settings")(control):
        return []
    unit = temperature_unit(ctx.loxconfig)
    return [
        AcSettingNumber(control, key="silent-mode-setting", name="Silent mode setting", icon="mdi:volume-off",
                        setting="SilentMode", command="setsilentmode/{value}", minimum=0, maximum=10, step=1),
        AcSettingNumber(control, key="default-target", name="Default target temperature",
                        icon="mdi:thermometer-check", setting="DefaultTargetTemp",
                        command="setdefaulttargettemp/{value}", minimum=-1, maximum=50 if unit != "°F" else 122,
                        step=0.5, unit=unit),
    ]


CONTROLS = spec_controls(
    TYPES,
    extra={Platform.SENSOR: _sensors, Platform.SELECT: _selects, Platform.NUMBER: _numbers},
    sensors=(
        SensorSpec(key="pause-until", state="pauseUntil", name="Pause until", device_class=SensorDeviceClass.TIMESTAMP,
                   value=pause_until, attributes=lambda v, c: {"constant": integer(v) == PAUSE_CONSTANT},
                   icon="mdi:pause-circle-outline"),
        SensorSpec(key="pause-reason", state="pauseReason", name="Pause reason", value=pause_reasons,
                   icon="mdi:pause-octagon-outline"),
        SensorSpec(key="pause-time", state="pauseTime", name="Pause time", device_class=SensorDeviceClass.DURATION,
                   unit=UnitOfTime.SECONDS, category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="default-fan", state="defaultFan", name="Default fan speed", value=integer,
                   category=EntityCategory.DIAGNOSTIC, icon="mdi:fan"),
        SensorSpec(key="silent-mode", state="silentMode", name="Silent mode", value=integer,
                   category=EntityCategory.DIAGNOSTIC, icon="mdi:volume-off"),
    ),
    buttons=(
        ButtonSpec(key="toggle", command="toggle", name="Toggle", icon="mdi:power"),
        ButtonSpec(key="cancel-pause", command="cancelpause", name="Cancel pause", state="pauseUntil",
                   icon="mdi:play-circle-outline"),
        ButtonSpec(key="stop-override", command="setoverride/0", name="Stop override", state="Override",
                   icon="mdi:timer-off-outline"),
    ),
)
