"""Ventilation blocks: the fan plus its presence, humidity, air-quality and
outdoor-temperature sensors.

The fan lives on the fan platform, the presence sensor on the binary sensor
platform and the other sensors on the sensor platform. The classes stay in
fan.py, sensor.py and binary_sensor.py; the factories import them lazily.

``controlInfo`` (JSON ``{level, title, desc, link, action}``) is the
diagnostic sensor "Control info": the level (ok, error, warning, info), with
the title, the description, the link and the action's name as attributes.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (CONCENTRATION_PARTS_PER_MILLION, PERCENTAGE,
                                 EntityCategory, Platform)

from ..helpers import get_or_create_device
from .base import ControlDef, SetupContext
from .spec import (ButtonSpec, NumberSpec, SensorSpec, SpecButton, SpecNumber,
                   SpecSensor, build_spec_entities, integer, json_value, mapped,
                   temperature_unit, text, unix_time)

# State of a Ventilation control -> platform of the sensor that shows it.
SUB_ENTITY_PLATFORMS = (
    ("presence", Platform.BINARY_SENSOR),
    ("humidityIndoor", Platform.SENSOR),
    ("airQualityIndoor", Platform.SENSOR),
    ("temperatureOutdoor", Platform.SENSOR),
)


def sub_entity_platforms(control: dict) -> dict[str, Platform]:
    """The state UUIDs of a Ventilation control that become sensors, with their platform.

    These UUIDs are the unique IDs of the sub-entities. The migration moves
    entities that older versions created on the fan platform.
    """
    states = control.get("states") or {}
    return {states[key]: platform for key, platform in SUB_ENTITY_PLATFORMS if key in states}


def _has(fan: dict, *names: str) -> bool:
    """Whether a detail flag allows a sub-entity; a missing flag does.

    Structure file 17.3 spells the humidity flag ``hasIndorHumidity`` (older
    structures ``hasIndoorHumidity``) and has no ``hasAirQuality``; the
    state alone then decides. Reading them with ``details[...]`` raised a
    KeyError and lost every sensor of the block.
    """
    details = fan.get("details") or {}
    for name in names:
        if name in details:
            return bool(details[name])
    return True


def _connected(fan: dict, name: str) -> bool:
    """Whether a parameter is connected to logic (then the app cannot set it)."""
    return bool((fan.get("details") or {}).get(name))


def _write_device(fan: dict) -> None:
    """Write the fan's device before any sensor does.

    The sensors share the fan's device and the device cache keeps what is
    written first. The platforms are set up in no fixed order, so every
    factory of a Ventilation calls this first.
    """
    get_or_create_device(fan["uuidAction"], fan["name"], "Ventilation", fan.get("room", ""))


CONTROL_INFO_LEVELS = {0: "ok", 1: "error", 2: "warning", 3: "info"}


def _control_info_level(value):
    info = json_value(value)
    return CONTROL_INFO_LEVELS.get(integer(info.get("level"))) if isinstance(info, dict) else None


def _control_info_attributes(value, control: dict) -> dict:
    info = json_value(value)
    if not isinstance(info, dict):
        return {}
    action = info.get("action") if isinstance(info.get("action"), dict) else {}
    return {"title": text(info.get("title")) or None, "description": text(info.get("desc")) or None,
            "link": text(info.get("link")) or None, "action": text(action.get("name")) or None}


def _ventilation(control: dict, ctx: SetupContext) -> list:
    from ..fan import LoxoneVentilation

    # The registry passes a copy with room and category already resolved.
    fan = control
    _write_device(fan)
    fan.update(
        {
            "type": "ventilation",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
    )
    return [LoxoneVentilation(**fan)]


def _presence(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    fan = control
    _write_device(fan)
    if not (_has(fan, "hasPresence") and "presence" in fan["states"]):
        return []
    presence = {
        "parent_id": fan["uuidAction"],
        "uuidAction": fan["states"]["presence"],
        "type": "presence",
        "room": fan.get("room", ""),
        "cat": fan.get("cat", ""),
        "name": fan["name"] + " - Presence",
        "device_class": "presence",
        "async_add_devices": ctx.async_add_entities,
        "config_entry": ctx.config_entry,
    }
    return [LoxoneDigitalSensor(presence)]


def _sensors(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneSensor

    fan = control
    _write_device(fan)
    entities = []
    if _has(fan, "hasIndorHumidity", "hasIndoorHumidity") and "humidityIndoor" in fan["states"]:
        humidity = {
            "parent_id": fan["uuidAction"],
            "uuidAction": fan["states"]["humidityIndoor"],
            "type": "analog",
            "room": fan.get("room", ""),
            "cat": fan.get("cat", ""),
            "name": fan["name"] + " - Humidity",
            "details": {"format": "%.1f%"},
            "device_class": "humidity",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
        entities.append(LoxoneSensor(**humidity))
    if _has(fan, "hasAirQuality") and "airQualityIndoor" in fan["states"]:
        air_quality = {
            "parent_id": fan["uuidAction"],
            "uuidAction": fan["states"]["airQualityIndoor"],
            "type": "analog",
            "room": fan.get("room", ""),
            "cat": fan.get("cat", ""),
            "name": fan["name"] + " - Air Quality",
            "details": {"format": "%.1fppm"},
            "device_class": "carbon_dioxide",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
        entities.append(LoxoneSensor(**air_quality))
    if "temperatureOutdoor" in fan["states"]:
        temperature = {
            "parent_id": fan["uuidAction"],
            "uuidAction": fan["states"]["temperatureOutdoor"],
            "type": "analog",
            "room": fan.get("room", ""),
            "cat": fan.get("cat", ""),
            "name": fan["name"] + " - Temperature",
            # The Miniserver sends temperatures in its own unit (msInfo.tempUnit).
            "details": {"format": "%.1f°F" if getattr(ctx.miniserver, "temp_unit", None) == 1 else "%.1f°C"},
            "device_class": "temperature",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
        entities.append(LoxoneSensor(**temperature))
    entities.extend(build_spec_entities(fan, _spec_sensors(ctx), SpecSensor))
    return entities


# ventReason (structure file 17.3); 2 and 3 are reserved.
VENT_REASONS = {
    0: "basic_ventilation", 1: "increased_ventilation", 4: "stop", 5: "window_open", 6: "turbo",
    7: "manual", 8: "exhaust", 9: "fall_asleep", 10: "frost_protection",
}
TEMPERATURE_SUPPORT = {-1: "cooling", 0: "off", 1: "heating"}

# Ventilation limits in %: a number when the app may set them, a sensor when
# the parameter is connected to logic (details has<Name>).
LIMITS = (
    ("presenceMin", "hasPresenceMin", "setPresenceMin", "Minimum speed with presence"),
    ("presenceMax", "hasPresenceMax", "setPresenceMax", "Maximum speed with presence"),
    ("absenceMin", "hasAbsenceMin", "setAbsenceMin", "Minimum speed without presence"),
    ("absenceMax", "hasAbsenceMax", "setAbsenceMax", "Maximum speed without presence"),
)


def _spec_sensors(ctx: SetupContext) -> list[SensorSpec]:
    unit = temperature_unit(ctx.loxconfig)
    temperature = {"device_class": SensorDeviceClass.TEMPERATURE, "unit": unit,
                   "state_class": SensorStateClass.MEASUREMENT}
    settings = {"category": EntityCategory.DIAGNOSTIC}
    return [
        SensorSpec(key="temperature_indoor", state="temperatureIndoor", name="Indoor temperature", **temperature),
        SensorSpec(key="temperature_target", state="temperatureTarget", name="Target temperature", **temperature),
        SensorSpec(key="speed", state="speed", name="Speed", unit=PERCENTAGE, icon="mdi:fan",
                   state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="vent_reason", state="ventReason", name="Ventilation reason",
                   device_class=SensorDeviceClass.ENUM, options=list(VENT_REASONS.values()),
                   value=mapped(VENT_REASONS)),
        SensorSpec(key="temperature_support", state="temperatureSupport", name="Temperature support",
                   device_class=SensorDeviceClass.ENUM, options=list(TEMPERATURE_SUPPORT.values()),
                   value=mapped(TEMPERATURE_SUPPORT)),
        SensorSpec(key="humidity_max", state="humidityMax", name="Maximum humidity", unit=PERCENTAGE,
                   device_class=SensorDeviceClass.HUMIDITY, **settings),
        SensorSpec(key="air_quality_max", state="airQualityMax", name="Maximum air quality",
                   unit=CONCENTRATION_PARTS_PER_MILLION, device_class=SensorDeviceClass.CO2, **settings),
        SensorSpec(key="frost_temperature", state="frostTemp", name="Frost protection temperature",
                   device_class=SensorDeviceClass.TEMPERATURE, unit=unit, **settings),
        SensorSpec(key="stopped_by", state="stoppedBy", name="Stopped by", value=text, **settings),
        # JSON {level, title, desc, link, action: {name, cmd}}; level 0 ok, 1 error, 2 warning, 3 info.
        SensorSpec(key="control_info", state="controlInfo", name="Control info", device_class=SensorDeviceClass.ENUM,
                   options=list(CONTROL_INFO_LEVELS.values()), value=_control_info_level,
                   attributes=_control_info_attributes, **settings),
        # Unix time; 0 when no timer runs.
        SensorSpec(key="overwrite_until", state="overwriteUntil", name="Override until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=unix_time, icon="mdi:timer-outline"),
        *(SensorSpec(key=state.lower(), state=state, name=name, unit=PERCENTAGE, icon="mdi:fan",
                     when=lambda c, d=detail: _connected(c, d), **settings)
          for state, detail, _, name in LIMITS),
    ]


NUMBERS = tuple(
    NumberSpec(key=state.lower(), state=state, name=name, command=command + "/{value}", unit=PERCENTAGE,
               icon="mdi:fan", category=EntityCategory.CONFIG, when=lambda c, d=detail: not _connected(c, d))
    for state, detail, command, name in LIMITS
)

BUTTONS = (
    ButtonSpec(key="ack_filter_change", name="Acknowledge filter change", command="ackFilterChange",
               icon="mdi:air-filter", category=EntityCategory.CONFIG),
)


def _numbers(control: dict, ctx: SetupContext) -> list:
    _write_device(control)
    return build_spec_entities(control, NUMBERS, SpecNumber)


def _buttons(control: dict, ctx: SetupContext) -> list:
    _write_device(control)
    return build_spec_entities(control, BUTTONS, SpecButton)


CONTROLS = (
    ControlDef(types=("Ventilation",), platform=Platform.FAN, factory=_ventilation),
    ControlDef(types=("Ventilation",), platform=Platform.BINARY_SENSOR, factory=_presence),
    ControlDef(types=("Ventilation",), platform=Platform.SENSOR, factory=_sensors),
    ControlDef(types=("Ventilation",), platform=Platform.NUMBER, factory=_numbers),
    ControlDef(types=("Ventilation",), platform=Platform.BUTTON, factory=_buttons),
)
