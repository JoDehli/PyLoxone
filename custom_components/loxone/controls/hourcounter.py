# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Hourcounter, the maintenance counter (structure file spec V17, p. 69).

The only entity is a sensor with the total operating time; the maintenance is
in the attributes. All times are in seconds, whatever ``stateUnit`` says. The
command ``reset`` is an entity service, see ``ACTIONS`` (registered in
``sensor.py``).

Not used: ``resetAll``, as it also clears the total operating time, and
``lastActivation``. The specification calls the latter a timestamp, but the
Loxone app 17.3 subtracts it from ``total``.

Follows the specification and the Loxone app, not checked on a Miniserver yet.
Based on the work of janvrska in PR #563.
"""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import Platform, UnitOfTime
from homeassistant.exceptions import ServiceValidationError

from ..const import SERVICE_RESET_MAINTENANCE_COUNTER, SUPPORT_HOURCOUNTER
from .base import ControlDef, ControlEntity, SetupContext

# name -> (schema, method of LoxoneHourcounterSensor)
ACTIONS: dict[str, tuple[dict, str]] = {
    SERVICE_RESET_MAINTENANCE_COUNTER: ({}, "async_reset_maintenance"),
}

_FLAGS = {"active": "active", "overdue": "maintenance_due"}
_SECONDS = {
    "maintenanceInterval": "maintenance_interval",
    "remaining": "maintenance_remaining",
    "overdueSince": "maintenance_overdue",
}
# These run along with the operating time.
_RUNNING = ("total", "remaining", "overdueSince")


class LoxoneHourcounterSensor(ControlEntity, SensorEntity):
    """The total operating time, with the maintenance as attributes."""

    _attr_translation_key = "hourcounter"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 1
    _attr_supported_features = SUPPORT_HOURCOUNTER

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:wrench-clock")
        self._states = control.get("states") or {}
        self._state_names = {
            self._states[name]: name for name in ("total", *_FLAGS, *_SECONDS) if self._states.get(name)
        }
        self._values: dict[str, int] = {}
        self._written: dict[str, int] | None = None

    @property
    def native_value(self) -> int | None:
        return self._values.get("total")

    async def event_handler(self, e) -> None:
        for uuid in self._state_names.keys() & e.data.keys():
            try:
                value = float(e.data[uuid])
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                self._values[self._state_names[uuid]] = int(value)
        # While it runs, once a minute is enough. When it stops, the exact
        # values are written.
        current = dict(self._values)
        if current.get("active"):
            current.update({name: current[name] // 60 for name in _RUNNING if name in current})
        if current != self._written:
            self._written = current
            self.async_schedule_update_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {}
        for state, name in _FLAGS.items():
            if state in self._states:
                value = self._values.get(state)
                attributes[name] = None if value is None else bool(value)
        for state, name in _SECONDS.items():
            if state in self._states:
                attributes[name] = self._values.get(state)
        return attributes

    async def async_reset_maintenance(self) -> None:
        """The maintenance is done: start its interval again."""
        # The Loxone app does not offer the command without an interval either.
        if self._values.get("maintenanceInterval") == 0:
            raise ServiceValidationError(f"{self.entity_id} has no maintenance interval set in Loxone")
        self.send("reset")


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneHourcounterSensor(control)]


CONTROLS = (ControlDef(types=("Hourcounter",), platform=Platform.SENSOR, factory=_sensor),)
