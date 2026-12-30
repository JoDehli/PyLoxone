"""Daytimer (Schedule block, structure file spec V17).

Details: ``analog`` (analog or digital output), ``text.on`` / ``text.off``
(digital) and ``format`` (analog). States: ``modeList``, ``mode``,
``override`` (remaining seconds), ``value``, ``entriesAndDefaultValue``
(a binary daytimer table, not used here), ``resetActive``,
``needsActivation``. Commands used: ``pulse``,
``startOverride/{value}/{seconds}``, ``stopOverride``.

The only entity is a sensor with the current output value. The commands are
entity services, see ``ACTIONS`` (registered in ``sensor.py``).
"""

from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from ..const import (SERVICE_DAYTIMER_ACTIVATE, SERVICE_DAYTIMER_START_OVERRIDE,
                     SERVICE_DAYTIMER_STOP_OVERRIDE, SUPPORT_DAYTIMER_OVERRIDE)
from ..helpers import clean_unit
from ..irc_schedule import parse_mode_list
from .base import ControlDef, ControlEntity, SetupContext

# name -> (schema, method of LoxoneDaytimerSensor). The range keeps out NaN and infinity.
ACTIONS: dict[str, tuple[Any, str]] = {
    SERVICE_DAYTIMER_START_OVERRIDE: (
        {
            vol.Required("value"): vol.All(vol.Coerce(float), vol.Range(min=-100000, max=100000)),
            vol.Required("duration"): vol.All(cv.time_period, vol.Range(min=timedelta(seconds=1))),
        },
        "async_start_override",
    ),
    SERVICE_DAYTIMER_STOP_OVERRIDE: ({}, "async_stop_override"),
    SERVICE_DAYTIMER_ACTIVATE: ({}, "async_activate"),
}


def _number(value: Any) -> float | None:
    """A finite number, or None for anything that is not one."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


class LoxoneDaytimerSensor(ControlEntity, SensorEntity):
    """The daytimer's output value with mode and override as attributes."""

    _attr_supported_features = SUPPORT_DAYTIMER_OVERRIDE
    # Counts down while an override runs: no need to keep every step.
    _unrecorded_attributes = frozenset({"override_remaining"})

    def __init__(self, control: dict) -> None:
        super().__init__(control, icon="mdi:calendar-clock")
        self._state_names = {uuid: name for name, uuid in (control.get("states") or {}).items()}
        self._values: dict[str, float | None] = {}
        self._modes: dict[int, str] = {}
        self.analog = bool(self.details.get("analog"))
        self._attr_native_value = None
        if self.analog:
            self._attr_native_unit_of_measurement = clean_unit(self.details.get("format") or "") or None
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["off", "on"]

    async def event_handler(self, e) -> None:
        changed = False
        for uuid in self._state_names.keys() & e.data.keys():
            name, raw = self._state_names[uuid], e.data[uuid]
            if name == "modeList":
                self._modes = {mode["id"]: mode["name"] for mode in parse_mode_list(raw)}
            elif name in ("value", "mode", "override", "resetActive", "needsActivation"):
                self._values[name] = _number(raw)
            else:
                continue
            changed = True
        if changed:
            value = self._values.get("value")
            if self.analog or value is None:
                self._attr_native_value = value
            else:
                self._attr_native_value = "on" if value else "off"
            self.async_schedule_update_ha_state()

    def _flag(self, name: str) -> bool | None:
        value = self._values.get(name)
        return None if value is None else bool(value)

    def _extra_attributes(self) -> dict[str, Any]:
        mode = self._values.get("mode")
        mode_id = None if mode is None else int(mode)
        attributes: dict[str, Any] = {
            "analog": self.analog,
            "mode_id": mode_id,
            "mode": self._modes.get(mode_id),
            "override_active": self._flag("override"),
            "override_remaining": self._values.get("override"),
            "reset_active": self._flag("resetActive"),
            "needs_activation": self._flag("needsActivation"),
        }
        value = self._values.get("value")
        if not self.analog and value is not None:
            attributes["value_text"] = (self.details.get("text") or {}).get("on" if value else "off")
        return attributes

    async def async_start_override(self, value: float, duration: timedelta) -> None:
        """Override the output with ``value`` for ``duration``."""
        if not self.analog and value not in (0, 1):
            raise ServiceValidationError(f"{self.entity_id} is digital, the value must be 0 or 1")
        number = f"{value:.10g}"
        self.send(f"startOverride/{number}/{int(duration.total_seconds())}")

    async def async_stop_override(self) -> None:
        self.send("stopOverride")

    async def async_activate(self) -> None:
        """Confirm an entry that needs activation, its value applies after that."""
        if "needsActivation" not in self._state_names.values():
            raise ServiceValidationError(f"{self.entity_id} has no entries that need activation")
        self.send("pulse")


def _sensor(control: dict, ctx: SetupContext) -> list:
    return [LoxoneDaytimerSensor(control)] if (control.get("states") or {}).get("value") else []


CONTROLS = (ControlDef(types=("Daytimer",), platform=Platform.SENSOR, factory=_sensor),)
