"""Meter blocks: one analog sensor per state (actual, total, negative total, level).

A storage meter with ``storageMax`` also gets its fill level in percent
(the state of charge for an energy storage such as a battery).

The readings of the current day, week, month and year (``totalDay`` ...
``totalYear``, and ``totalNegDay`` ... ``totalNegYear`` for meters that are
not unidirectional) are sensors too, disabled by default. Every meter of the
real structure files carries them.

The entity class stays in sensor.py; the factory imports it lazily.
"""

from __future__ import annotations

import logging

from homeassistant.const import Platform

from .base import ControlDef, SetupContext

_LOGGER = logging.getLogger(__name__)


PERIODS = (("Day", "today"), ("Week", "this week"), ("Month", "this month"), ("Year", "this year"))
PERIOD_TOTALS = tuple(
    (f"{prefix}{period}", f"{name} {label}", fmt)
    for prefix, name, fmt in (("total", "Total", "totalFormat"), ("totalNeg", "Total Neg", "totalFormatNeg"))
    for period, label in PERIODS
)
PERIOD_STATES = frozenset(state for state, _, _ in PERIOD_TOTALS)


def _meter(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneMeterChargeSensor, LoxoneMeterSensor

    _LOGGER.debug("Found Meter: %s", control)
    sensor = control
    device_info = LoxoneMeterSensor.create_device_info_from_sensor(sensor)
    entities = []

    for state_key, name_suffix, format_key in [
        ("actual", "Actual", "actualFormat"),
        ("total", "Total", "totalFormat"),
        # Spec (Structure File, Meter): "totalFormatNeg" - unavailable for
        # unidirectional meters, "available since 13.01". Fall back to
        # "totalFormat" for structures where the detail is missing.
        ("totalNeg", "Total Neg", "totalFormatNeg"),
        ("storage", "Level", "storageFormat"),
        *PERIOD_TOTALS,
    ]:
        if state_key in sensor["states"]:
            subsensor = {
                "device_info": device_info,
                "parent_id": sensor["uuidAction"],
                "uuidAction": sensor["states"][state_key],
                "type": "analog",
                "room": sensor.get("room", ""),
                "cat": sensor.get("cat", ""),
                "name": f"{sensor['name']} {name_suffix}",
                "details": {"format": sensor.get("details", {}).get(
                    format_key, sensor.get("details", {}).get("totalFormat"))
                },
                "async_add_devices": ctx.async_add_entities,
                "config_entry": ctx.config_entry,
                "storage": state_key == "storage",
            }
            if state_key in PERIOD_STATES:
                subsensor["enabled_default"] = False
            entities.append(LoxoneMeterSensor(**subsensor))
            if state_key == "storage":
                storage_max = _positive((sensor.get("details") or {}).get("storageMax"))
                if storage_max:
                    charge = dict(subsensor, name=f"{sensor['name']} State of charge")
                    entities.append(LoxoneMeterChargeSensor(storage_max=storage_max, **charge))
    return entities


def _positive(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


CONTROLS = (
    ControlDef(types=("Meter",), platform=Platform.SENSOR, factory=_meter),
)
