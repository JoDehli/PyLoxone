"""Ventilation blocks: the fan plus its presence, humidity, air-quality and
outdoor-temperature sensors.

The fan class and the sensor classes stay in fan.py, sensor.py and
binary_sensor.py; the factory imports them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from ..helpers import get_or_create_device
from .base import ControlDef, SetupContext


def _ventilation(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor
    from ..fan import LoxoneVentilation
    from ..sensor import LoxoneSensor

    # The registry passes a copy with room and category already resolved.
    entities = []
    fan = control
    # The sensors below share the fan's device. The device cache keeps what is
    # written first, so write the fan's own values before any sensor does.
    get_or_create_device(fan["uuidAction"], fan["name"], "Fan", fan.get("room", ""))
    fan.update(
        {
            "type": "ventilation",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
    )

    if fan["details"]["hasPresence"] and "presence" in fan["states"]:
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
        entities.append(LoxoneDigitalSensor(presence))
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
            "details": {"format": "%.1f°C"},
            "device_class": "temperature",
            "async_add_devices": ctx.async_add_entities,
            "config_entry": ctx.config_entry,
        }
        entities.append(LoxoneSensor(**temperature))

    entities.append(LoxoneVentilation(**fan))
    return entities


CONTROLS = (
    ControlDef(types=("Ventilation",), platform=Platform.FAN, factory=_ventilation),
)
