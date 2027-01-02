# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Meter blocks: one analog sensor per state (actual, total, negative total, level).

The entity class stays in sensor.py; the factory imports it lazily.
"""

from __future__ import annotations

import logging

from homeassistant.const import Platform

from .base import ControlDef, SetupContext

_LOGGER = logging.getLogger(__name__)


def _meter(control: dict, ctx: SetupContext) -> list:
    from ..sensor import LoxoneMeterSensor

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
    ]:
        if state_key in sensor["states"]:
            subsensor = {
                "device_info": device_info,
                "parent_id": sensor["uuidAction"],
                "uuidAction": sensor["states"][state_key],
                "type": "analog",
                "room": sensor.get("room", ""),
                "cat": sensor.get("cat", ""),
                "defaultIcon": sensor.get("defaultIcon"),
                "name": f"{sensor['name']} {name_suffix}",
                "details": {"format": sensor.get("details", {}).get(
                    format_key, sensor.get("details", {}).get("totalFormat"))
                },
                "async_add_devices": ctx.async_add_entities,
                "config_entry": ctx.config_entry,
            }
            entities.append(LoxoneMeterSensor(**subsensor))
    return entities


CONTROLS = (
    ControlDef(types=("Meter",), platform=Platform.SENSOR, factory=_meter),
)
