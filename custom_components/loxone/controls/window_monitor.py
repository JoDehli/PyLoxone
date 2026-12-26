"""Window and door monitors (WindowMonitor, #524).

Per monitor: its own window sensor (on while a window is open), one contact
sensor and one position sensor per contact it feeds (a connected device of
the monitor), plus its counter sensors. A contact that an earlier monitor lists is fed by
that monitor (see window_monitor.contacts_fed_by).

The entity classes stay in binary_sensor.py, sensor.py and window_monitor.py;
the factories import them lazily. A failing monitor is logged and skipped by
the registry (``build_control_entities``).
"""

from __future__ import annotations

from homeassistant.const import Platform

from .base import ControlDef, SetupContext


def _contacts(ctx: SetupContext) -> list:
    """All monitored contacts, computed once per platform setup."""
    from ..window_monitor import window_contacts

    return ctx.cached("window_contacts", lambda: window_contacts(ctx.loxconfig))


def _contact_sensors(control: dict, ctx: SetupContext) -> list:
    from ..window_monitor import LoxoneWindowContactSensor, LoxoneWindowMonitorSensor, contacts_fed_by, monitor_for

    # The monitor first: its device is the parent of the windows' devices.
    entities = []
    states = control.get("states") or {}
    if monitor_for(control) is not None and states.get("windowStates"):
        entities.append(LoxoneWindowMonitorSensor(control))
    entities += [LoxoneWindowContactSensor(contact) for contact in contacts_fed_by(ctx.loxconfig, control, _contacts(ctx))]
    return entities


def _position_and_count_sensors(control: dict, ctx: SetupContext) -> list:
    from ..window_monitor import (
        LoxoneWindowPositionSensor,
        contacts_fed_by,
        monitor_for,
        window_monitor_count_sensors,
    )

    entities = [
        LoxoneWindowPositionSensor(contact) for contact in contacts_fed_by(ctx.loxconfig, control, _contacts(ctx))
    ]
    monitor = monitor_for(control)
    if monitor is not None:
        entities += window_monitor_count_sensors([monitor])
    return entities


CONTROLS = (
    ControlDef(types=("WindowMonitor",), platform=Platform.BINARY_SENSOR, factory=_contact_sensors),
    ControlDef(types=("WindowMonitor",), platform=Platform.SENSOR, factory=_position_and_count_sensors),
)
