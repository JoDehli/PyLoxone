"""Ventilation blocks: the fan plus its presence, humidity, air-quality and
outdoor-temperature sensors.

The fan lives on the fan platform, the presence sensor on the binary sensor
platform and the other sensors on the sensor platform. The classes stay in
fan.py, sensor.py and binary_sensor.py; the factories import them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from ..helpers import get_or_create_device
from .base import ControlDef, SetupContext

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


def _write_device(fan: dict) -> None:
    """Write the fan's device before any sensor does.

    The sensors share the fan's device and the device cache keeps what is
    written first. The platforms are set up in no fixed order, so every
    factory of a Ventilation calls this first.
    """
    get_or_create_device(fan["uuidAction"], fan["name"], "Ventilation", fan.get("room", ""))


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
    if not (fan["details"]["hasPresence"] and "presence" in fan["states"]):
        return []
    presence = {
        "parent_id": fan["uuidAction"],
        "uuidAction": fan["states"]["presence"],
        "type": "presence",
        "room": fan.get("room", ""),
        "cat": fan.get("cat", ""),
        "name": fan["name"] + " - Presence",
        "device_class": "occupancy",
        "async_add_devices": ctx.async_add_entities,
        "config_entry": ctx.config_entry,
    }
    return [LoxoneDigitalSensor(presence)]


def _sensors(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneSensor

    fan = control
    _write_device(fan)
    entities = []
    if fan["details"]["hasIndoorHumidity"] and "humidityIndoor" in fan["states"]:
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
    if fan["details"]["hasAirQuality"] and "airQualityIndoor" in fan["states"]:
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
    return entities


CONTROLS = (
    ControlDef(types=("Ventilation",), platform=Platform.FAN, factory=_ventilation),
    ControlDef(types=("Ventilation",), platform=Platform.BINARY_SENSOR, factory=_presence),
    ControlDef(types=("Ventilation",), platform=Platform.SENSOR, factory=_sensors),
)
