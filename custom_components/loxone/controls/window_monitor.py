"""Window and door monitors (WindowMonitor, #524).

Per monitor: one contact sensor and one position sensor per contact it feeds,
plus its counter sensors. A contact that an earlier monitor lists is fed by
that monitor (see window_monitor.contacts_fed_by).

The entity classes stay in binary_sensor.py, sensor.py and window_monitor.py;
the factories import them lazily. A failing monitor is logged and skipped, as
before. The logger keeps its previous name.
"""

from __future__ import annotations

import logging

from homeassistant.const import Platform

from .base import ControlDef, SetupContext

_LOGGER = logging.getLogger("custom_components.loxone.window_monitor")


def _contact_sensors(control: dict, ctx: SetupContext) -> list:
    from ..window_monitor import LoxoneWindowContactSensor, contacts_fed_by

    try:
        return [LoxoneWindowContactSensor(contact) for contact in contacts_fed_by(ctx.loxconfig, control)]
    except Exception:
        _LOGGER.exception("Skipping WindowMonitor controls")
        return []


def _position_and_count_sensors(control: dict, ctx: SetupContext) -> list:
    from ..window_monitor import (
        LoxoneWindowPositionSensor,
        contacts_fed_by,
        monitor_for,
        window_monitor_count_sensors,
    )

    try:
        entities = [LoxoneWindowPositionSensor(contact) for contact in contacts_fed_by(ctx.loxconfig, control)]
        monitor = monitor_for(control)
        if monitor is not None:
            entities += window_monitor_count_sensors([monitor])
        return entities
    except Exception:
        _LOGGER.exception("Skipping WindowMonitor controls")
        return []


CONTROLS = (
    ControlDef(types=("WindowMonitor",), platform=Platform.BINARY_SENSOR, factory=_contact_sensors),
    ControlDef(types=("WindowMonitor",), platform=Platform.SENSOR, factory=_position_and_count_sensors),
)
